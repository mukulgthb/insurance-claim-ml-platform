# Linux networking and troubleshooting - Week 4 Task 2

## Layer model
DNS -> route -> TCP -> TLS (HTTPS) -> HTTP -> app. Identify the failing layer from the symptom.

## Host addressing (week4-network-baseline.txt)
lo 127.0.0.1/8; ens5 172.31.31.51/20 (DHCP); default gateway 172.31.16.1.
Public IP is NAT-ed by AWS and does not appear in `ip addr`.

## Bind comparison
| Bind | to 127.0.0.1 | to 172.31.31.51 |
|---|---|---|
| 127.0.0.1 | 200 (exit 0) | refused (exit 7) |
| 0.0.0.0 | 200 (exit 0) | 200 (exit 0) |
Exposure needs bind address AND security group/firewall to allow it. Port 8000 was never opened publicly.

## Failure table (week4-network-failures.txt, -firewall.txt, -port-conflict.txt)
| Test | Result | Layer |
|---|---|---|
| Wrong port 8001 | exit 7 | TCP refused |
| Bad hostname | exit 6 | DNS |
| /nothing | 404, exit 0 | HTTP |
| GET /predict | 405, exit 0 | HTTP |
| 404 with --fail | exit 22 | HTTP via curl flag |
| iptables DROP | exit 28 after timeout | packet filter |
| iptables REJECT tcp-reset | exit 7 immediately | packet filter |
| Second uvicorn on 8000 | errno 98 address already in use | bind |
Recovery: rules removed, no leftover, health 200.

## Review questions (edit in your own words)
- Refused vs timeout: refused = host answered, nothing listening; timeout = packets silently dropped or no response.
- Process vs socket vs port: process runs code; socket is IP:port:protocol owned by a process; port is only a number.
- TCP vs HTTP success: nc succeeding proves handshake only; frozen process still accepts TCP but HTTP times out.
- Port conflict: bind error errno 98; `ss -lntp 'sport = :8000'` shows owning PID.
