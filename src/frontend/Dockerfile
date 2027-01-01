FROM python:3.12-slim
WORKDIR /ui
COPY src/frontend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY --chmod=644 src/frontend/*.py src/frontend/
COPY --chmod=644 tests/integration/frontend/*.py tests/integration/frontend/
CMD ["streamlit", "run", "src/frontend/app.py", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
