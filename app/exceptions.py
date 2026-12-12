from functools import wraps
import sqlite3

from fastapi.responses import JSONResponse


def swallow(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except LookupError:
            return JSONResponse(status_code=404, content={"detail": "group not found"})
        except (ValueError, TypeError):
            return JSONResponse(status_code=422, content={"detail": "invalid request"})
        except sqlite3.Error:
            return JSONResponse(status_code=500, content={"detail": "database error"})

    return inner
