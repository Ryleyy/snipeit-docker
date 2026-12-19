FROM debian:12-slim

ARG CDW2SNIPE_VERSION=v1.0.0

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fL \
      "https://github.com/CampusTech/cdw2snipe/releases/download/${CDW2SNIPE_VERSION}/cdw2snipe-linux-amd64" \
      -o /usr/local/bin/cdw2snipe \
    && chmod +x /usr/local/bin/cdw2snipe

COPY watch.sh /usr/local/bin/watch.sh
COPY set_supplier.py /usr/local/bin/set_supplier.py
RUN chmod +x /usr/local/bin/watch.sh /usr/local/bin/set_supplier.py

# cdw2snipe.yaml lives here on a mounted volume -- `setup` writes field
# mappings back into it, so it must not be baked into the image.
WORKDIR /data

# No ENTRYPOINT: the default command watches, but any other command can be
# passed directly, e.g. `docker compose run --rm cdw2snipe cdw2snipe setup`
CMD ["/usr/local/bin/watch.sh"]
