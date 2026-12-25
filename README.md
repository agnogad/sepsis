<p align="center">
  <img src="assets/logo.png" alt="sepsis logo" width="160" />
</p>

<h1 align="center">sepsis</h1>

<p align="center">
  <strong>Zero-dependency, Gin-inspired HTTP/1.1 web framework built in pure <a href="https://blood-lang.org/">Blood</a>.</strong><br/>
  Built for raw throughput, sharp ownership guarantees, and zero GC pauses.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/language-Blood%200.0.20-C8102E?style=flat-square" alt="Blood 0.0.20" />
  <img src="https://img.shields.io/badge/dependencies-0-8B0000?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/tests-24%2F24%20passing-991B1B?style=flat-square" alt="Tests Passing" />
  <img src="https://img.shields.io/badge/lint-0%20findings-450A0A?style=flat-square" alt="Lint Clean" />
  <img src="https://img.shields.io/badge/binary-~734%20KB-DC2626?style=flat-square" alt="Binary Size" />
</p>

---

**sepsis** runs pure Blood through your HTTP veins: an O(1) static route fast-path, `SO_REUSEPORT` multi-worker listeners, real socket-flushed SSE/chunked streaming, built-in OpenAPI 3.1 & Prometheus metrics, and protocol-level smuggling defense — compiled down to a single ~734 KB native binary with zero external packages.

## Quickstart (17 lines)

```blood
namespace sepsis_quickstart

pub fn main() fails { std.sys.IoError } {
    provide { std.sys.Host } {
        let app = sepsis.default()
        app.get("/ping", "ping")
        app.get("/hello/:name", "hello")
        let _ = std.sys.Stdio.eprintln("sepsis quickstart on http://127.0.0.1:8082")
        app.run(sepsis.loopback_v4(8082u16)) { mut c, route =>
            match route {
                "ping" => c.ok_json("{\"message\":\"pong\"}"),
                "hello" => c.ok_json("{\"hello\":\"${c.param("name")}\"}"),
                _ => c.not_found("route not found"),
            }
        }?
    }
}
```

`sepsis.default()` wires up `request_id`, access logging, `/healthz`, `/readyz`, Prometheus `/metrics`, and live OpenAPI 3.1.0 `/openapi.json` out of the box.

## Performance — `sepsis` vs Go 1.27.4 `net/http`

Measured on the same machine with `python3 bench/bench.py` (`GET /ping`, 0 errors across all runs). `go-nethttp` runs with zero middleware; `sepsis-v2` runs full HTTP/1.1 parsing, smuggling checks, `request_id`, security headers, metrics, and access logging.

| Scenario | `sepsis-v1` (baseline) | **`sepsis-v2`** (8× `SO_REUSEPORT`) | `go-nethttp` (Go 1.27.4) |
|---|---:|---:|---:|
| **c=1, Keep-Alive ON** | 9,295 req/s (p95=0.15ms) | **12,184 req/s** (p50=0.07ms, **p95=0.10ms**) | 13,646 req/s (p50=0.06ms, p95=0.15ms) |
| **c=10, Keep-Alive ON** | 6,609 req/s (p99=30.31ms) | **10,385 req/s** (**p50=0.18ms**, **p95=1.15ms**) | 8,559 req/s (p50=0.43ms, p95=2.94ms) |
| **c=50, Keep-Alive ON** | 3,142 req/s (p99=57.54ms) | **3,548 req/s** (**p50=1.41ms**) | 3,481 req/s (p50=2.71ms) |
| **c=1, Keep-Alive OFF** | 4,189 req/s | **3,313 req/s** (**p50=0.26ms**, **p95=0.54ms**, **p99=0.75ms**) | 2,786 req/s (p50=0.29ms, p95=0.63ms, p99=0.82ms) |
| **c=10, Keep-Alive OFF** | 3,061 req/s | **2,393 req/s** (**p99=7.15ms**) | 2,453 req/s (p99=7.95ms) |

Reproduce with `bench/bench.py` and `bench/go_nethttp_bench.go`.

## What's in the Veins

- **O(1) Static Router + Dynamic Matching** — Exact static hash-map fast-path; dynamic `:param` and `*wildcard` fallback with deterministic priority (`static > :param > *wildcard`), conflict detection (`try_add`), `RedirectTrailingSlash` (`301`/`307`), `RedirectFixedPath`, nested `Group.subgroup()`, and custom `NoRoute`/`NoMethod` handlers.
- **HTTP/1.1 Core & Hardening** — Keep-Alive with reusable socket buffers, `Transfer-Encoding: chunked` encode/decode, `HEAD` semantics, multi-value headers (`Set-Cookie`), `HttpLimits` (`413`/`431`), CRLF injection stripping, request smuggling guards (`CL+TE`, conflicting duplicate `Content-Length`, chunk-size overflow, negative `Content-Length`), and `send_overload_503` backpressure (`503` + `Retry-After`).
- **Real Streaming** — `ChunkedWriter` and `SseWriter` take ownership of the linear `std.os.Fd`, send headers immediately, and flush each chunk or Server-Sent Event straight to the wire.
- **True Concurrency & Drain** — `SO_REUSEPORT` multi-worker listeners (`listen_tcp_opts`), `std.sync.Channel<std.os.Fd>` worker pools, and `std.sync.Atomic<u64>` active-connection draining (`wait_for_drain`).
- **Middleware Pulse** — `cors` (preflight `204`, credentials, expose headers), `security` (`HSTS`, `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), `basic_auth` (`constant_time_eq` + stdlib Base64), `api_key` / `Authorization: Bearer`, IP-scoped `keyed_rate_limit` (TTL + max-entry eviction), RFC 1952 `gzip` (`std.compress.gzip`), `max_body`, `recovery`, `request_id`, and text or structured JSON access logging.
- **Context & Binding** — `param`, `param_i64`, `query`, `query_i64`, `query_bool`, `query_array`, `header_or`, `cookie`, `set_cookie` (`HttpOnly`, `Secure`, `SameSite`, `Max-Age`, `Path`, `Domain`), `application/x-www-form-urlencoded`, `multipart/form-data` (file uploads), `bind_json<T>`, `bind_query`, `bind_header`, validators (`required`, `min_len`, `max_len`, `range_i64`, `enum`, `email`), `Accept` negotiation, `client_ip` (trusted proxy allowlist), and response shortcuts (`ok_json`, `created_json`, `bad_request`, `unauthorized`, `forbidden`, `not_found`, `internal_error`).
- **Static File Server** — MIME detection, FNV-1a `ETag`, `If-None-Match` (`304`), `Range` (`206 Partial Content` / `416`), and traversal protection (`..`, `%2e%2e`, `%00`, `\\` → `403`).
- **Built-in Observability & OpenAPI** — `GET /healthz`, `GET /readyz` (`503 draining` on shutdown), Prometheus text `GET /metrics`, and live-generated OpenAPI 3.1.0 `GET /openapi.json`.
- **Env Config** — `ServerConfig.from_env()` loads `SEPSIS_PORT`, `SEPSIS_WORKERS`, `SEPSIS_MAX_CONNS`, and `SEPSIS_LOG_FORMAT=json`.

## Architecture

| File | Responsibility |
|---|---|
| `lib.blood` | Public entrypoints (`new`, `default`, `group`, `loopback_v4`, `version`) |
| `http.blood` | HTTP/1.1 parser, chunked codec, multi-value headers, limits, smuggling guards |
| `router.blood` | O(1) static route map, `:param`/`*wildcard` matcher, conflict checks, redirects |
| `context.blood` | Request/response `Context`, DX shortcuts, cookies, binding, flow control |
| `form.blood` | Form urlencoded, multipart parser, validators, `Accept` negotiation, SSE framing |
| `middleware.blood` | CORS, security, Basic Auth, API key/Bearer, keyed rate limiter, gzip, logging |
| `streaming.blood` | Linear-Fd `ChunkedWriter` and `SseWriter` with immediate socket flush |
| `observability.blood` | Prometheus `Metrics`, structured JSON logs, OpenAPI 3.1 generator |
| `static.blood` | Static file serving, MIME, ETag/`304`, `Range` (`206`/`416`), traversal guard |
| `server.blood` | `Engine`, nested `Group`, `ServerConfig.from_env()`, `SO_REUSEPORT`, drain, `503` backpressure |
| `examples/` | `quickstart` (17-line REST API) and `demo` (8-worker `SO_REUSEPORT` server) |

## Build & Verify

```sh
blood check                                              # ok: check
blood test                                               # 24/24 passed
blood lint                                               # ok: 0 lint findings
blood build sepsis_demo.main -o ./sepsis-demo            # 838 KB native binary
blood build sepsis_quickstart.main -o ./sepsis-quickstart # 734 KB native binary
```

## Blood 0.0.20 Notes

`sepsis` works strictly within Blood 0.0.20's guarantees — no stubs, no fake workarounds:
- Closures are second-class, so routes bind `str` handler keys to an inline dispatch callback (`app.run(addr) { mut c, handler => ... }`).
- `std.os` exposes `SIGINT`/`SIGTERM` constants without `sigaction`/`signalfd` syscalls yet; connection draining (`wait_for_drain`) and `/readyz` → `503` are implemented and live-tested.
- `std.sys.Net` does not yet expose `SO_RCVTIMEO`/`SO_SNDTIMEO`, TLS, or HTTP/2.

See [PARITY.md](PARITY.md) for the full verification matrix.

## License

MIT
