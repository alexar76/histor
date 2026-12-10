FROM python:3.13.18-slim-trixie
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY histor ./histor
RUN python -m pip install --no-cache-dir uv==0.11.17 \
 && UV_PROJECT_ENVIRONMENT=/opt/venv uv sync --frozen --no-dev --no-editable \
 && python -m pip uninstall -y uv
ENV HISTOR_DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
CMD ["/opt/venv/bin/uvicorn", "histor.witness_api:create_witness_app", "--factory", "--host", "0.0.0.0", "--port", "9496"]
