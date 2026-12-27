# The reading half: Chromium and the recorder. No key, no database, nothing of HISTOR's but its robots.txt and digest code.
# Build from histor/: docker build -f webmcp/reader.Dockerfile -t histor-web-reader .
FROM python:3.13-slim-trixie
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libatomic1 \
 && pip install --no-cache-dir "playwright==1.66.1" "awr>=2.0,<3" "cryptography>=50.0.2" "httpx>=0.27" \
 && playwright install --with-deps --only-shell chromium \
 && rm -rf /var/lib/apt/lists/* /root/.cache
WORKDIR /app
COPY histor ./histor
COPY webmcp/weblog ./weblog
COPY webmcp/sites.txt ./sites.txt
RUN mkdir -p /state /out && chown 65532:65532 /state /out && python -c "import weblog.read, weblog.discover"
USER 65532:65532
ENV HOME=/tmp
ENTRYPOINT ["python", "-m"]
CMD ["weblog.read"]
