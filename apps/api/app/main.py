from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app import places, trips
from app.problems import ProblemError, handle_problem, handle_validation

app = FastAPI(title="TripPlanner API", version="0.2.0")
app.add_exception_handler(ProblemError, handle_problem)
app.add_exception_handler(RequestValidationError, handle_validation)
app.include_router(trips.router)
app.include_router(places.router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
