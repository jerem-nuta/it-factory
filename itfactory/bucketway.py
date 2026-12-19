"""2.5f: the one way out of the database: from PostgreSQL's container to the bucket of Restore to any minute, and to nothing else.

The database that comes with IT Factory is on networks with no way out (docker-compose.yml, scripts/check.sh). pgBackRest runs in its container, and
has to reach Nutanix Objects: scripts/pitr.sh adds this relay, a container of IT Factory's own image with no key, no volume and no right, on a
second internal network with the database. The name of Objects leads there from the database. For each connection it gets, the relay opens one to
the bucket's address and port (BUCKET_HOST, BUCKET_PORT), never to anything else, and passes the bytes both ways. They are TLS between pgBackRest
and Objects, whose certificate pgBackRest checks: the relay cannot read them.

    python -m itfactory.bucketway            in the container it-factory-bucket
    python -m itfactory.bucketway alive      Docker's check of that container: it listens (the bucket itself is not asked)
"""
import asyncio
import os
import socket
import sys
import time

CHUNK = 256 * 1024
PATIENCE = 10  # seconds for the bucket to answer
QUIET = 60  # the same trouble is said once a minute at most
ALIVE = ("127.0.0.1", 8079)  # for Docker's check, inside the container only
_said: dict[str, float] = {}


def say(words: str) -> None:
    """One line in the log of the container (Maintenance, Logs)."""
    now = time.monotonic()
    if now - _said.get(words, -QUIET) >= QUIET:
        _said[words] = now
        print(words, file=sys.stderr, flush=True)


async def _pass(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """The bytes of one side to the other, until it ends."""
    try:
        while data := await reader.read(CHUNK):
            writer.write(data)
            await writer.drain()
        if writer.can_write_eof():
            writer.write_eof()
    except OSError:  # one side went away: the other one has nothing more to wait for
        writer.close()


async def relay(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, host: str, port: int) -> None:
    """One connection of pgBackRest: the same one to the bucket, and the bytes both ways."""
    out = None
    try:
        back, out = await asyncio.wait_for(asyncio.open_connection(host, port), PATIENCE)
        await asyncio.gather(_pass(reader, out), _pass(back, writer))
    except (OSError, TimeoutError) as e:
        say(f"The bucket does not answer: {host}:{port}: {e or type(e).__name__}")
    finally:
        for w in (out, writer):
            if w is not None:
                w.close()


async def serve(host: str, port: int, listen: str = "0.0.0.0") -> asyncio.Server:  # noqa: S104  its own container, on networks of its own, no port published
    """Take the connections of the database on the port of the bucket."""
    return await asyncio.start_server(lambda r, w: relay(r, w, host, port), listen, port)


async def main() -> None:
    """The container: the relay, and a port of its own for Docker's check."""
    host, port = os.environ["BUCKET_HOST"], int(os.environ["BUCKET_PORT"])
    server = await serve(host, port)
    alive = await asyncio.start_server(lambda r, w: w.close(), *ALIVE)
    print(f"From the database to {host}:{port}, and nowhere else.", file=sys.stderr, flush=True)
    async with server, alive:
        await server.serve_forever()


if __name__ == "__main__":
    if sys.argv[1:] == ["alive"]:
        socket.create_connection(ALIVE, 3).close()
    else:
        asyncio.run(main())
