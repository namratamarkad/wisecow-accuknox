FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends cowsay fortune-mod fortunes-min socat \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=0555 wisecow.sh /usr/local/bin/wisecow.sh
USER 10001:10001
EXPOSE 4499
ENTRYPOINT ["/usr/local/bin/wisecow.sh"]
