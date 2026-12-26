"""Real-wire checks for the Matrix loopback HTTP client, using owned listeners."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]


def request_parts(connection):
    wire = bytearray()
    while b"\r\n\r\n" not in wire:
        chunk = connection.recv(4096)
        assert chunk, "client closed before completing the request head"
        wire.extend(chunk)
        assert len(wire) < 16384
    head, _, body = bytes(wire).partition(b"\r\n\r\n")
    data = bytearray(body)
    lines = head.split(b"\r\n")
    headers = dict(line.split(b": ", 1) for line in lines[1:])
    wanted = int(headers.get(b"Content-Length", b"0"))
    while len(data) < wanted:
        chunk = connection.recv(min(4096, wanted - len(data)))
        assert chunk, "client closed before completing the request body"
        data.extend(chunk)
    return lines[0], headers, data


def peer(listener, mode):
    connection, _ = listener.accept()
    with connection:
        connection.settimeout(8)
        method, headers, request = request_parts(connection)
        assert headers[b"Host"] == f"127.0.0.1:{listener.getsockname()[1]}".encode()
        assert headers[b"Connection"] == b"close"
        assert headers[b"Accept-Encoding"] == b"identity"
        if mode == "transfer":
            assert method == b"POST /echo?example=1 HTTP/1.1"
            assert headers[b"Content-Type"] == b"application/octet-stream"
            assert request == "é".encode() * 131072
            connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\n\xc3")
            time.sleep(0.04)
            connection.sendall(b"\xa9data")
        else:
            assert method == b"GET / HTTP/1.1" and not request
            assert connection.recv(1) == b"", f"{mode} did not close the upstream socket"


def invoke(interpreter, artifact, mode, port, watch_port=None):
    arguments = [mode, str(port)]
    if watch_port is not None:
        arguments.append(str(watch_port))
    completed = subprocess.run(
        [str(interpreter), "--no-ai", str(artifact), "--", *arguments],
        timeout=12, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0 and completed.stdout.strip() == mode, (
        mode, completed.returncode, completed.stdout, completed.stderr
    )


def run_profile(compiler, interpreter, stdlib, temp, binary):
    artifact = temp / ("wire-client-binary.nil" if binary else "wire-client.nil")
    flags = ["--emit-binary-nil"] if binary else []
    subprocess.run(
        [str(compiler), "--quiet", "--no-bundle", *flags, "-I", str(stdlib),
         "-I", str(ROOT / "src"), "-o", str(artifact),
         str(ROOT / "tests" / "wire-client.matrix")],
        check=True, timeout=60,
    )
    for mode in ("transfer", "cancelled", "deadline", "refused"):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.settimeout(8)
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            if mode == "refused":
                # Reserve the port without listening so another test cannot take it.
                invoke(interpreter, artifact, mode, port)
                continue
            listener.listen(3)
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                watch_port = probe.getsockname()[1]
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(peer, listener, mode)
                invoke(interpreter, artifact, mode, port, watch_port if mode == "transfer" else None)
                future.result(timeout=8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("interpreter", type=Path)
    parser.add_argument("stdlib", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="nil-http-client-") as temporary:
        for binary in (False, True):
            run_profile(args.compiler, args.interpreter, args.stdlib, Path(temporary), binary)
    print("HTTP loopback transfer, readiness isolation, cancellation, deadline, and refusal passed on textual and binary NIL.")
