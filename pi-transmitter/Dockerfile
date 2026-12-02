FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-evdev python3-lgpio && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY transmitter.py .
CMD ["/usr/bin/python3", "-u", "transmitter.py"]
