from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ProblemError(Exception):
    def __init__(self, status: int, code: str, title: str, **extensions: object) -> None:
        super().__init__(title)
        self.status = status
        self.body = {
            "type": f"urn:tripplanner:problem:{code}",
            "title": title,
            "status": status,
            **extensions,
        }


async def handle_problem(request: Request, exc: ProblemError) -> JSONResponse:
    return JSONResponse(exc.body, status_code=exc.status, media_type="application/problem+json")


async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    return await handle_problem(
        request,
        ProblemError(422, "invalid_request", "請求內容不合法"),
    )
