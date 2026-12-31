# The API in a container. `uv run poe test-image` builds it and compares what it answers
# with the package, and so does CI.
#
#     docker build --tag colnorm .
#     docker run --rm --publish 127.0.0.1:8000:8000 colnorm

FROM python:3.14-slim AS build
RUN pip install --no-cache-dir --root-user-action=ignore uv==0.11.32
ENV UV_PROJECT_ENVIRONMENT=/app UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /project
# The dependencies go first: they change less than the code, and Docker keeps them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra api --no-install-project
COPY README.md LICENSE LICENSE-DATA.md ./
COPY src ./src
RUN uv sync --locked --no-dev --extra api --no-editable

FROM python:3.14-slim
COPY --from=build /app /app
ENV PATH=/app/bin:$PATH
# It writes nothing and needs no permission.
USER nobody
EXPOSE 8000
HEALTHCHECK --start-period=20s --start-interval=1s --interval=30s --timeout=5s \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health')"]
CMD ["colnorm", "serve", "--host", "0.0.0.0"]
