"""A stand-in Redis server for a machine without Redis (development and local load tests only).

    uv run --with lupa python -m scripts.loadtest.fake_redis 6390

(lupa adds the scripting a Celery worker needs.)

It keeps everything in this one Python process: slower than Redis, and emptied when it stops.

Phase: 8
"""

import sys

from fakeredis import TcpFakeServer


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 6390
    server = TcpFakeServer(("127.0.0.1", port), server_type="redis")
    print(f"Stand-in Redis on 127.0.0.1:{port} (Ctrl+C to stop)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
