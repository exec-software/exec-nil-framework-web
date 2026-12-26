# nil-web

Build server-rendered websites and HTTP endpoints in
[Matrix](https://github.com/exec-software/exec-nil-framework). nil-web
matches requests to named handlers, renders `.nilhtml` pages, and serves
static files. A handler takes a request record and returns a response, so
you can test application behavior without opening a socket.

[Support Execute Software on Ko-fi](https://ko-fi.com/execsoftware)

## Run the example

Use a NIL SDK with the socket, random, rooted file snapshot, and binary text
APIs. The [CI workflow](.github/workflows/test.yml) pins a compatible
[framework revision](https://github.com/exec-software/exec-nil-framework/tree/93515c3d4c2b6e0e7c3b870eb283fce26392d613).
To build it from source, follow the
[SDK build guide](https://github.com/exec-software/exec-nil-framework/blob/93515c3d4c2b6e0e7c3b870eb283fce26392d613/docs/getting-started/index.md)
at that revision.

The shell scripts look for `../exec-nil-framework/sdk` by default. If the
SDK is elsewhere, set `NIL_SDK` to the directory containing `nilcompiler`,
`nilinterpreter`, and `nilstd/`. Run these commands from this repository in
a POSIX shell.

```sh
./scripts/demo.sh
./scripts/serve.sh
```

The first command prints responses to sample requests. The second starts
the example on [127.0.0.1:8080](http://127.0.0.1:8080/). In another terminal,
try a route with a path parameter.

```sh
curl -fsS http://127.0.0.1:8080/hello/Ada
```

The server returns `<h1>Hello, Ada</h1>`. Try [the posts page](http://127.0.0.1:8080/posts)
to see a layout and a loop, then press **Ctrl+C** in the server terminal
to stop it.

## Follow a request

Start in [the example application](src/main.matrix). Its `demo-routes`
table connects the path above to a handler.

```matrix
set routes to get-route with routes being routes, pattern being "/hello/:name", handler being "hello"
```

1. [Middleware](src/nilweb/middleware/chain.matrix) runs guards before
   dispatch. The example checks the host and limits the body to 64 KiB.
2. The [router](src/nilweb/routing/router.matrix) captures `Ada` as `name`.
   The application dispatches `hello` to `hello-page`, which HTML-escapes it.
3. Finishers add response headers. The [server](src/nilweb/server/engine.matrix)
   writes the response and manages the connection.

For pages with shared markup, see the [posts template](web/posts.nilhtml)
and its [layout](web/layouts/main.nilhtml). Publish values through a
[template context](src/nilweb/template/context.matrix). A tag such as
`<%= post.title %>` reads an escaped value from that context. Template
files are trusted application code.

## Render a page without the server

For a desktop view, call [`render-isolated`](src/nilweb/template/render.matrix)
(`render_isolated` in Ny) with the same `name`, `page-data`, and `root` as
`render-file`. Each call reads the trusted template, layouts, and includes
from disk. It leaves the server cache untouched and shares the server’s
escaping, control flow, and error reporting.

The [standalone example](tests/isolated-render.matrix) runs under the
interpreter and as a native executable. The shared server cache still
requires the interpreter. With a native-capable SDK in `NIL_SDK`, run
`./tests/test-isolated-render.sh` to check both routes and verify cache
isolation in the interpreter.

## Configure the server

[nil.web.nildata](nil.web.nildata) configures the listener, virtual hosts,
template and public directories, and optional logs. To edit templates while
the example is running, enable timestamp checks and choose an alternate port.

```sh
NILWEB_RELOAD=1 NILWEB_PORT=9000 ./scripts/serve.sh
```

See the [HTTP and configuration reference](docs/http.md) for request limits,
virtual host matching, session cookies, log flushing, and static file
validation. The [session store](src/nilweb/session/session.matrix) lives
in the server process. Multiple listeners do not share it.

## Make a client request

The [HTTP client](src/nilweb/http/client.matrix) sends a single request over
loopback HTTP or certificate-verified HTTPS. Poll it from your event loop,
then pass response bytes to the [response decoder](src/nilweb/http/response_framing.matrix).
For server-sent events, feed the decoded body to the [event stream parser](src/nilweb/http/sse.matrix).

See [client setup and limits](docs/http.md#outbound-http-and-https) for SDK
requirements, certificate trust, cancellation, and the loopback test.

## Status

The server handles HTTP/1.0 and HTTP/1.1 through the NIL interpreter.
Socket I/O is nonblocking. Handlers and filesystem operations run
synchronously on the event loop. A slow handler can delay other requests.

For inbound HTTPS, run a TLS terminator in front of the server. The server
profile excludes HTTP/2, automatic response compression, reverse proxying,
and native networking.
The [platform checks](https://github.com/exec-software/exec-nil-framework-web/actions/workflows/test.yml)
exercise the interpreter on Linux, Windows, and Intel and Apple Silicon
macOS against the pinned framework source. They cover that source build
only.

## Run the tests

```sh
./scripts/test.sh
```

The [unit suite](tests/run-tests.matrix) runs in the interpreter. The
[platform harness](scripts/test-platform.py) also exercises loopback HTTP,
request framing, deadlines, and [static file behavior](tests/test_static_snapshot.py).

[Contributing](CONTRIBUTING.md) · [Contributors](contributors.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
