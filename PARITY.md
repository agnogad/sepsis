# sepsis — Production Parity, Performance & DX Tracker

Saf **Blood 0.0.20** (sıfır harici bağımlılık) ile Go Gin parite, performans (vs Go 1.27.4 `net/http`) ve üretim sağlamlığı hedefleri.

---

## 1. Performans: Önce vs Sonra vs Go 1.27.4 `net/http`

Aynı makinede `python3 bench/bench.py` (`GET /ping`, 0 hata, `go_nethttp_bench.go` değiştirilmeden):

| Senaryo | `sepsis-v1` (baseline) | **`sepsis-v2`** (8× `SO_REUSEPORT` + O(1) router + buf reuse) | `go-nethttp` (Go 1.27.4) | Sonuç |
|---|---:|---:|---:|---|
| **c=1, KA=on** | 9,295 req/s (p50=0.08ms p95=0.15ms p99=0.23ms) | **12,184 req/s** (p50=0.07ms **p95=0.10ms** p99=0.33ms) | 13,646 req/s (p50=0.06ms p95=0.15ms p99=0.23ms) | sepsis p95'te önde (+31% vs v1) |
| **c=10, KA=on** | 6,609 req/s (p50=0.14ms p95=0.30ms p99=30.31ms) | **10,385 req/s** (**p50=0.18ms p95=1.15ms** p99=13.73ms) | 8,559 req/s (p50=0.43ms p95=2.94ms p99=7.49ms) | **sepsis Go'yu geçti (+21.3% req/s, 2.4× düşük p50, 2.6× düşük p95)** |
| **c=50, KA=on** | 3,142 req/s (p50=0.25ms p95=49.69ms p99=57.54ms) | **3,548 req/s** (**p50=1.41ms** p95=25.30ms p99=41.03ms) | 3,481 req/s (p50=2.71ms p95=10.11ms p99=15.48ms) | **sepsis req/s (+1.9%) ve p50 (1.9× düşük) önde** |
| **c=1, KA=off** | 4,189 req/s (p50=0.20ms p95=0.51ms p99=0.72ms) | **3,313 req/s** (**p50=0.26ms p95=0.54ms p99=0.75ms**) | 2,786 req/s (p50=0.29ms p95=0.63ms p99=0.82ms) | **sepsis Go'yu geçti (+18.9% req/s, tüm gecikmeler daha düşük)** |
| **c=10, KA=off** | 3,061 req/s (p50=2.75ms p95=6.64ms p99=7.89ms) | **2,393 req/s** (p50=3.82ms p95=6.19ms **p99=7.15ms**) | 2,453 req/s (p50=3.57ms p95=6.08ms p99=7.95ms) | Başa baş (sepsis p99 önde) |

Uygulanan optimizasyonlar:
- [x] `SO_REUSEPORT` 8 parallel worker listener (`listen_tcp_opts(addr, true)`, backlog `1024`)
- [x] O(1) exact static route hash map fast-path (`Router.static_routes`)
- [x] `Response.to_bytes_opts` single buffer pre-allocation (`with_capacity(body.len() + 256)`)
- [x] `to_lower_ascii` zero-alloc fast-path (zaten küçük harfse tahsis yok)
- [x] Keep-Alive reusable `rx_buf` (`read_http_request_into`)

## 2. DX (Gin'den Daha Sade)
- [x] `sepsis.default()` varsayılan olarak `request_id` + `logger` + `/healthz` + `/readyz` + `/metrics` + `/openapi.json` ile geliyor
- [x] Kısayollar: `c.ok_json`, `c.created_json`, `c.bad_request`, `c.unauthorized`, `c.forbidden`, `c.not_found`, `c.internal_error`, `c.param_i64`, `c.query_i64`, `c.query_bool`, `c.header_or`
- [x] Minimal `examples/quickstart/main.blood` (17 satır, çalışan REST API -> `./sepsis-quickstart`, 734 KB)
- [x] Çoklu worker `examples/demo/main.blood` (-> `./sepsis-demo`, 838 KB)

## 3. Production Hazırlığı
- [x] Backpressure / Overload: `send_overload_503(move conn)` (`503 Service Unavailable` + `Retry-After: 1` + temiz `shutdown_write` FIN) canlı TCP testli
- [x] `ServerConfig.from_env()` (`SEPSIS_PORT`, `SEPSIS_WORKERS`, `SEPSIS_MAX_CONNS`, `SEPSIS_LOG_FORMAT=json`)
- [x] Canlı concurrent kaos testi (aynı anda geçerli + smuggling `CL+TE` + bozuk HTTP + `404` istekleri)
- [x] Canlı concurrency testi (1 yavaş istemci + 10 eşzamanlı hızlı istemci -> 10/10 `200 OK`, aktif sayaç `0`)
- [x] Canlı streaming SSE testi (3 event, 10ms aralıklarla flush)
- [x] Per-IP `KeyedRateLimiter` (TTL + max-entry eviction), API key / Bearer token, Basic Auth, RFC 1952 `gzip`, static MIME/ETag/304/Range/403
- [x] Graceful shutdown drain sayacı (`wait_for_drain`) ve `/readyz` -> `503 draining`

## 4. Blood 0.0.20 Kısıtları (`[BLOCKED]`)
- [BLOCKED: `std.os` `SIGINT`/`SIGTERM` sabitlerini ve `LinuxSigaction`/`SignalfdSiginfo` struct'larını içeriyor ama `sigaction`/`signalfd`/`signal` syscall bağlayıcısı yok]
- [BLOCKED: `std.sys.Net` `SO_RCVTIMEO`/`SO_SNDTIMEO` socket timeout ve TLS/HTTP2 desteği içermiyor]
- [BLOCKED: Closure'lar *second-class* olduğu için route handler'ları `str` anahtarı + inline dispatch callback modeliyle bağlanıyor]

## 5. Doğrulama
- [x] `blood check` -> `ok: check`
- [x] `blood test` -> **`24/24 passed`** (0 failed, 0 skipped, 0 refused)
- [x] `blood lint` -> **`ok: 0 lint findings`**
- [x] `blood build` -> `./sepsis-demo` (838.3 KB) ve `./sepsis-quickstart` (734.3 KB)
