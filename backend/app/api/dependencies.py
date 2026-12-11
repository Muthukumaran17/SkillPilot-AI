from fastapi import Header, HTTPException, status


def verify_student_authorization(
    target_student_id: int,
    x_authenticated_student_id: int | None = Header(default=None),
) -> int:
    """Enforce student authorization whenever an authenticated student header is present.

    Note: Full token/JWT authentication is a pending prerequisite; when an upstream
    auth layer or caller supplies X-Authenticated-Student-Id, mismatched student IDs
    are rejected with HTTP 403 Forbidden rather than trusting URL or body student_id.
    """
    if (
        x_authenticated_student_id is not None
        and x_authenticated_student_id != target_student_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: authenticated student cannot access another student's data.",
        )
    return target_student_id
