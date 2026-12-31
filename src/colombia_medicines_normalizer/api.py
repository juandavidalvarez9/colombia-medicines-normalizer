"""The API: the normalizer for other programs, over HTTP.

`colnorm serve` starts it. `POST /normalize` takes a list of descriptions and gives,
for each one and in the same order, what `normalize` gives, so the library, the command
and the API say the same. The documentation is made from this code: `/openapi.json` for
a program and `/docs` for a person, where `/` leads too.

It needs FastAPI and uvicorn, which come with `colombia-medicines-normalizer[api]`. Only
this file imports them.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, StringConstraints

from colombia_medicines_normalizer import __version__, sources
from colombia_medicines_normalizer.normalizer import Normalized, normalize

# The time to read a text grows faster than its length, so both have a limit. The
# longest text of the CUM has 407 characters.
MOST_TEXTS = 1_000
LONGEST_TEXT = 1_000
# In bytes. Room for that many texts of that length, also with accents.
LARGEST_BODY = 4 * MOST_TEXTS * LONGEST_TEXT

ABOUT = """\
Turns descriptions of medicines registered in Colombia into active ingredients,
strengths and dosage forms.

It uses rules and lists, and does not guess: what a description does not say, or can be
read in two ways, stays empty, and `missing` says why. An amount whose ingredient is not
known is given too, in a component without `ingredient`.

It can be wrong. The README of the project says how often, and its limits. It is not
medical advice.
"""


class Descriptions(BaseModel):
    """The descriptions to read."""

    descriptions: Annotated[
        list[Annotated[str, StringConstraints(max_length=LONGEST_TEXT)]],
        Field(
            max_length=MOST_TEXTS,
            examples=[
                ["ACETAMINOFEN 500 MG + CAFEINA 65 MG TABLETAS", "ACTRON 400 MG"]
            ],
        ),
    ]


class Results(BaseModel):
    """What each description says, in the order they were sent."""

    results: list[Normalized]


class Health(BaseModel):
    """The API is ready, with this version and these lists."""

    version: str
    cum_release: Annotated[
        str, Field(description="The date of the CUM that the lists come from")
    ]


class Problem(BaseModel):
    """A part of the request that cannot be used."""

    loc: Annotated[list[str | int], Field(description="Where it is in the request")]
    msg: str
    type: str


class Problems(BaseModel):
    """Why the request was not read. No description of it was."""

    detail: list[Problem]


@asynccontextmanager
async def _ready(_: FastAPI) -> AsyncIterator[None]:
    """Read the lists before the first request, which would wait for them."""
    normalize("")
    yield


app = FastAPI(
    title="colombia-medicines-normalizer",
    version=__version__,
    description=ABOUT,
    license_info={"name": "MIT", "identifier": "MIT"},
    lifespan=_ready,
    max_body_size=LARGEST_BODY,
    redoc_url=None,
)


@app.exception_handler(RequestValidationError)
async def _refuse(_: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong without sending back the text, which can be long or broken."""
    detail = [
        {key: each[key] for key in ("loc", "msg", "type")} for each in error.errors()
    ]
    return JSONResponse({"detail": detail}, status_code=422)


# Not `async`: reading is work for the processor, and would stop the other requests.
@app.post(
    "/normalize",
    operation_id="normalize",
    summary="Read descriptions of medicines",
    responses={
        400: {"description": "The body is not text in UTF-8"},
        413: {"description": f"The body has more than {LARGEST_BODY:,} bytes"},
        422: {"model": Problems, "description": "The request is not as it says here"},
    },
)
def post_normalize(request: Descriptions) -> Results:
    """Give the ingredients, the strengths and the dosage form of each description.

    There is one result for each description, in the same order, also when nothing could
    be read in it.
    """
    return Results(results=[normalize(text) for text in request.descriptions])


@app.get("/health", operation_id="health", summary="Say that the API is ready")
def get_health() -> Health:
    """Answer once the lists are loaded, with the version and the date of the CUM."""
    manifest: dict[str, Any] = json.loads(
        (sources.DEFAULT_DEST / sources.MANIFEST).read_text(encoding="utf-8")
    )
    return Health(
        version=__version__,
        cum_release=manifest["cum"]["release"].removeprefix("data-"),
    )


# Not in the documentation: it is only for a person who opens the address in a browser.
@app.get("/", include_in_schema=False)
def get_root() -> RedirectResponse:
    return RedirectResponse("/docs")


def serve(host: str, port: int) -> None:
    """Answer requests until the process is stopped."""
    uvicorn.run(app, host=host, port=port)
