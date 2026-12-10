from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from scripts.seed_demo import seed_data
from src.config.runtime import SEED_DEMO
from src.domain.spec import TITLE
from src.middlewares.headers import response_headers
from src.middlewares.trace import trace_request
from src.models.base import Base, engine
from src.routes import batches, datasets, handovers, project, releases, reviews, runs, session
from src.services.errors import BusinessError

logger = logging.getLogger('uvicorn.error')


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    if SEED_DEMO:
        try:
            logger.info('Demo data %s', seed_data())
        except Exception:
            logger.exception('Demo seed failed')
    yield


app = FastAPI(title=TITLE, lifespan=lifespan, openapi_url='/api/openapi.json',
              docs_url=None, redoc_url=None)
app.middleware('http')(trace_request)
app.middleware('http')(response_headers)

for route in (project, session, datasets, runs, reviews, releases, handovers, batches):
    app.include_router(route.router)


@app.exception_handler(BusinessError)
async def business_error(_request: Request, error: BusinessError):
    payload = {'detail': str(error)}
    if getattr(error, 'code', None):
        payload['code'] = error.code
    return JSONResponse(payload, status_code=error.status)


@app.exception_handler(RequestValidationError)
async def request_error(_request: Request, error: RequestValidationError):
    details = [{'loc': issue['loc'], 'msg': issue['msg'], 'type': issue['type']} for issue in error.errors()]
    return JSONResponse({'detail': details}, status_code=422)
