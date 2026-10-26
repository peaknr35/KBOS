FROM python:3.12-slim
RUN useradd --create-home --uid 10001 runner && mkdir -p /work && chown runner /work
WORKDIR /srv
COPY server.py .
USER runner
EXPOSE 8790
CMD ["python", "-I", "/srv/server.py"]
