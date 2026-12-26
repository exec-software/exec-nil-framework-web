# HTTP and configuration reference

The [example server](../src/main.matrix) reads [nil.web.nildata](../nil.web.nildata)
at startup. The [settings module](../src/nilweb/config/settings.matrix)
expects schema `nil.web.v1`. A missing file uses defaults. A malformed file
or an unknown schema produces a diagnostic and also falls back to defaults.
The example then applies environment overrides. Check the startup output
before relying on the configured listener or site rules.

## Listener and sites

| Setting | Environment variable | Behavior |
| --- | --- | --- |
| Configuration file | `NILWEB_CONFIG` | Selects a file other than `nil.web.nildata`. |
| `host`, `port` | `NILWEB_HOST`, `NILWEB_PORT` | The example listens on `127.0.0.1:8080` by default. |
| `connectionLimit` | Set in the file | Defaults to 1,024 open connections. The server closes additional connections. |
| `accessLog`, `errorLog` | `NILWEB_ACCESS_LOG`, `NILWEB_ERROR_LOG` | File paths. Logging is off by default. |
| `sharePort` | `NILWEB_SHARE_PORT` | Requests a shared listening port on Linux or macOS. The Windows provider keeps a single listener. |
| `reloadTemplates` | `NILWEB_RELOAD` | Checks template modification times during rendering. |

Any nonempty value enables the two environment switches, including `0`.
To turn either feature off, unset the variable and set the corresponding
file entry to `false`.

A site has a `templateRoot`, a `publicRoot`, and an optional `host`.
Matching strips the port and ignores case. List each hostname explicitly.
A site with no `host` serves as the default. With no default, an unknown
host returns 404.

```text
  sites is an array
    item is an object
      host is "one.example"
      templateRoot is "sites/one"
      publicRoot is "sites/one/public"
    end object
    item is an object
      templateRoot is "web"
      publicRoot is "web/public"
    end object
  end array
```

The [template engine](../src/nilweb/template/render.matrix) caches each
parsed file on first use. A timestamp-preserving edit can remain cached even
with reload enabled. Layouts and includes share the application's trust
boundary. Keep them separate from user uploads.

## Connections and framing

The [event loop](../src/nilweb/server/engine.matrix) polls sockets for
nonblocking transfers. HTTP/1.1 connections persist by default. HTTP/1.0
clients must opt into keep-alive. A connection can serve up to 1,000
requests. The initial idle timeout is 10 seconds, a partial request has a
fixed 20-second deadline, and the idle timeout between requests is 30 seconds.
Additional fragments do not reset the partial request deadline.

The [framer](../src/nilweb/http/framing.matrix) caps each wire request,
headers included, at 1 MiB. One additional socket read can retain up to
64 KiB of pipelined data. Application middleware can set a smaller body limit.

- Lines require CRLF. Identical repeated `Content-Length` values are allowed.
  Malformed or conflicting lengths, or a length with a transfer encoding,
  cause a final error response and connection closure.
- Chunked bodies are decoded within the same cap. Extensions and trailers
  are validated. Trailers are discarded. Other transfer codings are rejected.
- The engine retains surplus bytes across response writes. Complete requests
  can finish after the client closes its write side.
- An HTTP/1.1 request with `Expect` receives 417. Clients can retry without
  the expectation. HTTP/1.0 `100-continue` is ignored.

[Wire tests](../scripts/test-http-wire.py) exercise message boundaries,
backpressure, half-closed connections, and deadlines.

## Static files

The [static file handler](../src/nilweb/static/files.matrix) reads a snapshot
of a regular file under the configured public root. A single handle supplies
the content and metadata. The limit is 2 MiB. Larger files return 413.
Missing files and other read refusals return 404. Unknown extensions use
`application/octet-stream`.

Keep the public directory under application control. The handler rejects
traversal components, drive syntax, backslashes, doubled separators, NUL,
and dotfiles. The runtime rejects symlinks and Windows reparse points below
the trusted root, including intermediate directories. Hard links placed
inside the root and privileged mount changes remain outside this protection.

The strong ETag is the quoted lowercase SHA-256 digest of the returned bytes.
Revalidation reads and hashes the file again, even when its size and timestamp
are unchanged. Date conditions accept canonical IMF-fixdate at one-second
resolution. Unsupported date values are ignored.

1. `If-Match` uses strong comparison and takes precedence over
   `If-Unmodified-Since`. A failed precondition returns 412.
2. `If-None-Match` uses weak comparison and takes precedence over
   `If-Modified-Since`. A match returns 304 for GET or HEAD and 412 for
   other applicable methods. A 304 includes validators and cache policy
   without a body, `Content-Length`, or `Content-Type`.
3. GET supports one byte range, including open-ended and suffix ranges.
   A partial response returns 206 with `Content-Range`. A start beyond
   the file returns 416 with its length. Multiple ranges, unknown units,
   and ranges on empty files are ignored.
4. Only a matching strong `If-Range` tag permits the partial response.
   Date-form or weak tags and mismatches select the whole representation.
   HEAD ignores ranges and reports the full length without a body.

## Sessions and logs

The [session module](../src/nilweb/session/session.matrix) uses 16 bytes of
system entropy for each 32-character hexadecimal ID. Handle a failed
`begin-session` as an error. Cookies use `HttpOnly`, `SameSite=Lax`,
`Path=/`, and a `Max-Age` matching the store lifetime. Set `Secure` for
HTTPS. The in-memory store belongs to one process.

The [logger](../src/nilweb/log/access.matrix) writes Combined Log Format
access entries and a separate error log. It replaces quotes, backslashes,
control bytes, and DEL with spaces and trims surrounding whitespace.
Malformed requests use a dash for the request line. Buffers flush while
idle or at 64 lines. Use `flush-now` before a controlled shutdown. A failed
write discards the batch and increments `dropped-count`. Abrupt process
termination can lose buffered lines.

## Outbound HTTP and HTTPS

The [client](../src/nilweb/http/client.matrix) sends one HTTP/1.1 request
per connection. It supports GET, HEAD, and POST, owns the Host and framing
headers, caps the request at 1 MiB, and follows no redirects.

- `start-client(port, method, target, fields, body, timeout-ms)` connects
  to `127.0.0.1` over plain HTTP.
- `start-https-client(host, port, method, target, fields, body, ca-file, timeout-ms)`
  resolves the host and verifies the certificate against the original
  host name or IP address. Choose a trusted destination in the application.
  Pass an empty `ca-file` for OpenSSL’s default trust paths or a PEM file
  for explicit trust roots.

Use an interpreter with nonblocking numeric connections, asynchronous
resolution, and a monotonic clock. HTTPS also requires the TLS-enabled
Linux interpreter. The server workflow’s SDK pin covers the server tests.
Check that your SDK provides `nil.std.net.begin_tls` and `poll_tls` before
building a client.

Call `poll-client(client)` from the event loop. Each poll transfers up to
64 KiB in each direction without changing the server’s watch set or ready
queue. The deadline covers connection setup and transfers. Polls report
`pending`, `bytes`, `eof`, `error`, or `cancelled`. Call `cancel-client`
to release the socket when the response finishes or you stop reading.

Use [response framing](../src/nilweb/http/response_framing.matrix) to
separate the headers, body, and surplus bytes. Start with
`make-response-decoder(body-limit)` or `make-head-response-decoder()` for
HEAD. Pass raw fragments to `feed-response` and signal EOF with
`finish-response`. Check each batch for a failure before consuming its body.

To exercise loopback HTTP with textual and binary NIL, set `NIL_SDK` to a
packaged SDK and run this command from the repository root.

```sh
python3 tests/test_http_client.py "$NIL_SDK/nilcompiler" "$NIL_SDK/nilinterpreter" "$NIL_SDK/nilstd"
```

### Server-sent events

Create a decoder with [`make-sse-decoder`](../src/nilweb/http/sse.matrix)
and pass transfer-decoded UTF-8 body fragments to `feed-sse`. Each successful
call returns completed events in wire order with names, data, and last event
IDs. Line endings, UTF-8 code points, and the initial byte order mark can
span fragments. A blank line dispatches a complete event. At EOF,
`finish-sse` drops any unfinished event. The decoder records a bounded retry
hint. The application handles reconnection and delivery.

Fragments and lines are limited to 64 KiB each. Buffered data fields are
limited to 256 KiB including line terminators. Malformed UTF-8 or a limit
violation closes the decoder and discards that call’s events. Metadata from
successful calls remains available. See the [HTML event stream rules](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation).
