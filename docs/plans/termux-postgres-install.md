# Termux Postgres + pgvector Install Guide

> Status: ✅ verified 2026-06-06 — native Termux backend ↔ Ubuntu (proot-distro) Postgres 18.4 + pgvector 0.8.1 over TCP loopback, HNSW indexes building cleanly.
> Linked from: `.scientifix/plan_20260606T131226.md` PREREQ-B.

## Why proot-distro Ubuntu (not native Termux)

The native Termux `postgresql` and `pgvector` (built from source) work for **storage and query** of vectors, but **`CREATE INDEX … USING hnsw`** and **`USING ivfflat`** both `SIGILL` (illegal instruction) on Cortex-A715 / Bionic libc — confirmed across compile flags (`-march=native`, `-march=armv8-a`, `-O0`, `OPTFLAGS=""`).

The crash is in pgvector's index-build code path (shared between HNSW and ivfflat). It's reproducible with vanilla pgvector 0.8.2 source. Vector type, INSERT, distance operators (`<->`, `<=>`, `<#>`), and seq-scan queries all work fine natively.

Ubuntu (via `proot-distro`) ships **`postgresql-18-pgvector 0.8.1-2`** as an apt package built against glibc. HNSW + ivfflat work cleanly there.

## Architecture

```
┌─ Termux (native, Bionic libc) ─────────────────┐
│                                                │
│  FastAPI backend (backend/main.py)             │
│  psycopg 3.3.4 (pure-Python)                   │
│  pgvector 0.4.2 (Python adapter)               │
│                                                │
│        │ TCP 127.0.0.1:5433                    │
│        ▼                                       │
│  ┌─ proot-distro Ubuntu 26.04 ──────────────┐  │
│  │                                          │  │
│  │  postgresql-18 (18.4-0ubuntu0.26.04.1)   │  │
│  │  postgresql-18-pgvector (0.8.1-2)        │  │
│  │  Cluster: /var/lib/postgresql/18/main    │  │
│  │  Config:  /etc/postgresql/18/main/       │  │
│  │  Logs:    /tmp/pg-ubuntu.log             │  │
│  │                                          │  │
│  └──────────────────────────────────────────┘  │
└────────────────────────────────────────────────┘
```

proot shares the host network namespace, so anything Ubuntu binds on `127.0.0.1:5433` is reachable from native Termux on the same address. We use 5433 (not 5432) to leave the native Termux Postgres slot open if needed.

## One-time setup

```sh
# 1. Termux side — Python clients (already done if PREREQ-B was run)
pip install psycopg pgvector SQLAlchemy alembic networkx pytest-timeout
# NOTE: NOT psycopg[binary] — that wheel does not exist for Android Bionic libc.

# 2. Ubuntu side — apt packages
proot-distro login ubuntu -- bash -lc '
  export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
  apt update
  apt install -y postgresql-18 postgresql-18-pgvector
'

# 3. Ubuntu side — initdb cluster manually
# (apt postinst auto-init usually fails inside proot — systemd not present)
proot-distro login ubuntu -- bash -lc '
  export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
  mkdir -p /var/lib/postgresql/18/main
  chown -R postgres:postgres /var/lib/postgresql/18
  chmod 0700 /var/lib/postgresql/18/main
  su postgres -s /bin/bash -c "/usr/lib/postgresql/18/bin/initdb \
      -D /var/lib/postgresql/18/main \
      --auth-local trust --auth-host trust \
      --encoding UTF8 --locale C"
'

# 4. Create kgf_test (one-time per cluster)
proot-distro login ubuntu --shared-tmp -- bash -lc '
  export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
  su postgres -s /bin/bash -c "/usr/lib/postgresql/18/bin/pg_ctl \
      -D /var/lib/postgresql/18/main \
      -l /tmp/pg-ubuntu.log \
      -o \"-p 5433 -h 127.0.0.1\" start"
  sleep 2
  su postgres -s /bin/bash -c "psql -p 5433 -d postgres -c \"CREATE DATABASE kgf_test;\""
  su postgres -s /bin/bash -c "psql -p 5433 -d kgf_test -c \"CREATE EXTENSION vector;\""
'
```

## Persistent daemon (for backend operation)

Each `proot-distro login` call ends when its bash exits — `pg_ctl start` daemonizes but the daemon's parent is reaped. So we wrap the proot session in `setsid nohup` to detach:

```sh
setsid nohup proot-distro login ubuntu --shared-tmp -- bash -lc '
  export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
  su postgres -s /bin/bash -c "/usr/lib/postgresql/18/bin/pg_ctl \
      -D /var/lib/postgresql/18/main \
      -l /tmp/pg-ubuntu.log \
      -o \"-p 5433 -h 127.0.0.1\" start"
  sleep 86400   # keep proot bash alive so the postmaster has a live parent
' > /data/data/com.termux/files/usr/tmp/proot-pg.out 2>&1 &
disown
```

A wrapper script for this lives at `scripts/start-pg-ubuntu.sh` (to be added in Commit 3).

## Backend connection string

```python
# backend/db_postgres.py (to be added in Commit 3)
DATABASE_URL = "postgresql://postgres@127.0.0.1:5433/kgf_test"

# psycopg 3 (pure Python)
import psycopg
from pgvector.psycopg import register_vector
conn = psycopg.connect(DATABASE_URL)
register_vector(conn)
```

For SQLAlchemy 2.0:
```python
from sqlalchemy import create_engine
engine = create_engine("postgresql+psycopg://postgres@127.0.0.1:5433/kgf_test")
```

## Verification gate (PREREQ-B)

Run this from native Termux to confirm the whole pipeline:

```sh
python3 -c "
import psycopg
from pgvector.psycopg import register_vector
conn = psycopg.connect('host=127.0.0.1 port=5433 dbname=kgf_test user=postgres')
register_vector(conn)
with conn.cursor() as cur:
    cur.execute('CREATE TABLE IF NOT EXISTS gate (id int, v vector(3));')
    cur.execute(\"INSERT INTO gate VALUES (1, '[1,2,3]'), (2, '[4,5,6]');\")
    cur.execute('CREATE INDEX IF NOT EXISTS gate_hnsw ON gate USING hnsw (v vector_cosine_ops);')
    cur.execute(\"SELECT id, v <=> '[1,1,1]' AS cos FROM gate ORDER BY cos;\")
    print('ANN order:', cur.fetchall())
    cur.execute('DROP TABLE gate;')
    conn.commit()
print('OK: HNSW gate passed end-to-end')
"
```

Expected output:
```
ANN order: [(2, 0.013072457560346584), (1, 0.07417990022744858)]
OK: HNSW gate passed end-to-end
```

## Known gotchas

- **`$USER` is empty on Termux** — Android UID-based usernames bypass the Linux `passwd` convention. Always `export USER=$(whoami)` before any tool that reads `$USER` (initdb, pg_ctl, etc.).
- **proot postinst doesn't fully run** — apt's auto-cluster-init fails silently inside proot (systemd missing). Always `pg_createcluster` or manual `initdb` after `apt install postgresql-N`.
- **proot session ephemerality** — each `proot-distro login` is reaped on exit. `pg_ctl start` alone won't survive. Use `setsid nohup … sleep 86400` wrapper.
- **`postmaster.pid` lock conflicts** — if the Ubuntu PG crashes (or the proot session is killed without clean shutdown), the lock file lingers. `rm /var/lib/postgresql/18/main/postmaster.pid` before restarting.
- **psycopg 3 vs psycopg2** — backend uses `psycopg` (v3, pure-Python). Don't mix in `psycopg2-binary` (which the user installed inside Ubuntu for ad-hoc scripts — it's separate, lives in the chroot).
- **Native Termux pgvector**: the source build (`~/pgvector-build`) is left in place for reference but **not used** at runtime. The native Termux Postgres data dir (`~/pg_data`) is also leftover; if you want to delete it, `rm -rf ~/pg_data ~/pgvector-build`.

## Failure mode tracking

| Symptom | Cause | Fix |
|---|---|---|
| `dlopen failed: cannot locate symbol "acos"` | Bionic puts math fns in libm.so, glibc folds them into libc | rebuild with `SHLIB_LINK="-lm"` (native build) or use Ubuntu (recommended) |
| `signal 4: Illegal instruction` during `CREATE INDEX` | Native pgvector build on Cortex-A715 | use Ubuntu pgvector (this doc) |
| `pg_isready: no response` after `pg_ctl start` from proot | proot session ended, daemon was reaped | use `setsid nohup` wrapper |
| `lock file "postmaster.pid" already exists` | stale lock from crashed prior session | `rm /var/lib/postgresql/18/main/postmaster.pid` |
| `data directory has wrong ownership` (during initdb) | proot UID emulation mismatch | `chown -R postgres:postgres` + `su postgres -c initdb` |
