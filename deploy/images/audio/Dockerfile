FROM python:3.12-slim@sha256:646fb0bca3dd3ea1bcc6feb72c17ed16eed6e10cffc732fcc1478bd3e7f02d7b AS build

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY deploy/images/audio/requirements.lock ./
RUN python -m venv /opt/media-bridge-audio \
    && /opt/media-bridge-audio/bin/pip install --no-cache-dir --require-hashes \
       --only-binary=:all: -r requirements.lock \
    && /opt/media-bridge-audio/bin/python -c "import av"
COPY deploy/images/audio/server.py deploy/images/audio/clean.py /opt/media-bridge-audio/

FROM python:3.12-slim@sha256:646fb0bca3dd3ea1bcc6feb72c17ed16eed6e10cffc732fcc1478bd3e7f02d7b

ENV PATH=/opt/media-bridge-audio/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN groupadd --gid 10001 media-bridge \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin media-bridge
COPY --from=build /opt/media-bridge-audio /opt/media-bridge-audio
WORKDIR /srv/media-bridge
USER 10001:10001
EXPOSE 8090
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=4 \
  CMD ["python", "/opt/media-bridge-audio/server.py", "--health"]
CMD ["python", "/opt/media-bridge-audio/server.py"]
