FROM python:3.12-slim
WORKDIR /app
# Cache dependencies separately so source edits only rebuild the application layers.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
# Keep Windows file permissions from marking Python modules as executables.
ENV PYTHONPATH=/app/src
COPY --chmod=644 src/backend/*.py src/backend/
COPY --chmod=644 scripts/*.py scripts/
COPY --chmod=644 tests/*.py tests/
COPY --chmod=644 tests/unit/*.py tests/unit/
COPY --chmod=644 tests/integration/backend/*.py tests/integration/backend/
COPY --chmod=644 tests/evaluation/*.py tests/evaluation/
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
