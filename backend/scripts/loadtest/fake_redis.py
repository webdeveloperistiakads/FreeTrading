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
    # Python's servers queue only 5 connections that are not yet accepted, Redis 511. With 5, a
    # burst of new connections timed out here although a real Redis would have taken them.
    TcpFakeServer.request_queue_size = 511
    server = TcpFakeServer(("127.0.0.1", port), server_type="redis")
    print(f"Stand-in Redis on 127.0.0.1:{port} (Ctrl+C to stop)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
