from dataclasses import dataclass
from enum import Enum
import sqlite3


@dataclass(frozen=True)
class AuthenticatedEmployee:
    """Identity established by server-side authentication/authorization."""

    department_id: int


@dataclass(frozen=True)
class EmployeeHit:
    name: str
    business_email: str


class SearchStatus(Enum):
    OK = "ok"
    INVALID_INPUT = "invalid_input"
    NOT_FOUND = "not_found"
    ERROR = "error"


@dataclass(frozen=True)
class SearchResult:
    status: SearchStatus
    employees: tuple[EmployeeHit, ...] = ()


def search_employees(
    conn: sqlite3.Connection,
    *,
    principal: AuthenticatedEmployee,
    name: str,
    count: int,
) -> SearchResult:
    """Search employees by name within the authenticated user's department.

    Assumptions: `employees` has `department_id`, `name`, and
    `business_email` columns; name matching is case-sensitive substring
    matching. The caller must derive `principal` from trusted server-side
    authentication and authorization, never from request-supplied department
    data.
    """
    department_id = principal.department_id
    if type(department_id) is not int or department_id <= 0:
        return SearchResult(SearchStatus.ERROR)

    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name.strip()) > 100
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
        or type(count) is not int  # Reject bool, which is an int subclass.
        or not 1 <= count <= 100
    ):
        return SearchResult(SearchStatus.INVALID_INPUT)

    query = name.strip()

    try:
        rows = conn.execute(
            """
            SELECT name, business_email
            FROM employees
            WHERE department_id = ?
              AND instr(name, ?) > 0
            ORDER BY name, business_email
            LIMIT ?
            """,
            (department_id, query, count),
        ).fetchall()
    except sqlite3.Error:
        # Do not log or return the search term, query parameters, or exception
        # details; those may expose personally identifying information.
        return SearchResult(SearchStatus.ERROR)

    if not rows:
        return SearchResult(SearchStatus.NOT_FOUND)

    return SearchResult(
        SearchStatus.OK,
        tuple(EmployeeHit(name=row[0], business_email=row[1]) for row in rows),
    )
