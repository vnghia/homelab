FROM base

ARG OLD
ARG NEW

RUN apt-get install --update -y postgresql-common \
    && apt-get dist-clean
RUN /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y

RUN apt-get install --update -y --no-install-recommends \
    postgresql-${OLD} \
    postgresql-${NEW} \
    && apt-get dist-clean

RUN sed -i '/en_US.UTF-8/s/^# //g' /etc/locale.gen \
    && locale-gen

ENV PGBINOLD=/usr/lib/postgresql/${OLD}/bin
ENV PGBINNEW=/usr/lib/postgresql/${NEW}/bin
ENV PGDATAOLD=/mnt/postgresql/data/${OLD}
ENV PGDATANEW=/mnt/postgresql/data/${NEW}

COPY --chmod=0755 ./pgupgrade /usr/bin/pgupgrade

RUN useradd --create-home --shell /bin/bash user
USER user
WORKDIR /home/user

ENTRYPOINT ["pgupgrade"]
