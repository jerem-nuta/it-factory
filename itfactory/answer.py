"""2.6a: the answers of the API, written as JSON in the thread that made them.

FastAPI goes through every value of an answer once more (jsonable_encoder) before it writes it, and does it in the loop that all the
requests share: for the state of a page, 33 ms during which nobody else was served, where writing the JSON itself takes 2 ms. The routes
give plain dicts and lists: they are written at once, in their own thread, and go out as they are. What JSON does not know (a date, a set)
goes through FastAPI's way, as before.

The routers of itfactory/routes take their APIRouter here.
"""

import functools
import inspect
import json

import fastapi
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute
from starlette.responses import Response


def write(content) -> Response | None:
    """A JSON answer, as FastAPI would write it; None for what it must write itself."""
    try:
        body = json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=jsonable_encoder)
    except (TypeError, ValueError):  # a key that is not a word or a number, a number that JSON has not
        return None
    return Response(body.encode("utf-8"), media_type="application/json")


def quick(fn):
    """A route whose dict or list is written in its own thread. Left as it is: one that is async, or that sets a header or a cookie on the side."""
    if inspect.iscoroutinefunction(fn) or getattr(fn, "quick", False):
        return fn
    if any(isinstance(p.annotation, type) and issubclass(p.annotation, Response) for p in inspect.signature(fn).parameters.values()):
        return fn

    @functools.wraps(fn)
    def answered(*a, **kw):
        out = fn(*a, **kw)
        return (write(out) or out) if isinstance(out, (dict, list)) else out
    answered.quick = True
    return answered


class Route(APIRoute):
    """A route of IT Factory."""

    def __init__(self, path: str, endpoint, **kw):
        super().__init__(path, quick(endpoint), **kw)


def APIRouter(*a, **kw) -> fastapi.APIRouter:  # noqa: N802  it takes the place of FastAPI's own
    """FastAPI's router, with the routes of IT Factory."""
    return fastapi.APIRouter(*a, route_class=Route, **kw)
