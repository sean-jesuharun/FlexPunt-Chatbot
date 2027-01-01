FROM python:3.12-slim
WORKDIR /app
# Cache dependencies separately so source edits only rebuild the application layers.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
# Keep Windows file permissions from marking Python modules as executables.
COPY --chmod=644 backend/*.py backend/
COPY --chmod=644 tests/*.py tests/
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
