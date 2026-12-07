# Linux service management (systemd) - Week 4 Task 1

## Model
systemd is PID 1. It supervises units; `multi-user.target` is the normal boot target.
Services must stay in the foreground (Type=simple). After= orders, Wants=/Requires= pull in.

## Unit directives (deployment/systemd/insurance-api.service)
| Directive | Why |
|---|---|
| After=network.target | ordering only |
| StartLimitIntervalSec=60, StartLimitBurst=5 | stop crash loops; in [Unit] |
| User/Group=ubuntu | non-root |
| WorkingDirectory | no shell, so no cwd otherwise |
| EnvironmentFile=/etc/insurance-api/insurance-api.env | non-secret config: APP_ENV, APP_HOST, APP_PORT, LOG_LEVEL |
| ExecStart=.venv/bin/python -m uvicorn ... | venv python finds its packages via pyvenv.cfg; no activation needed |
| Restart=on-failure, RestartSec=3 | recover from crashes, not from deliberate stops |
| WantedBy=multi-user.target | what `enable` hooks into |

start vs enable: start = now; enable = at boot.
daemon-reload re-reads unit files; restart restarts the process. Env-file edits need only restart (proved in week4-systemd-config-change.txt).

## Scenarios (evidence in docs/evidence/)
| Scenario | Observed | File |
|---|---|---|
| Kill main process | kill -9: PID 21379 -> 23085, NRestarts 1 -> 2 | week4-systemd-kill.txt |
| Manual stop | stays stopped; curl refused | week4-systemd-manual-stop.txt |
| Wrong path | status=203/EXEC, "Unable to locate executable" | week4-systemd-wrong-path.txt |
| Crash loop | 5 x status=1/FAILURE ~3s apart, then "Start request repeated too quickly" | week4-systemd-crash-loop.txt |
| Frozen process | kill -STOP: status active (running), curl exit 28 | week4-systemd-frozen.txt |
| Bad LOG_LEVEL | Uvicorn rejects value, status=2/INVALIDARGUMENT, restart loop | week4-systemd-bad-config.txt |
| Reboot | enabled service started automatically, health 200 | week4-systemd-reboot.txt |
| SSH disconnect | PENDING | week4-systemd-ssh-disconnect.txt |
| HTTP 500, process alive | PENDING (needs Task 6 readiness work) | - |

## Review questions (edit in your own words)
1. systemd vs startup script: a script starts once; systemd tracks, restarts, orders, logs, limits.
2. always vs on-failure: always also restarts after clean exit; neither restarts after systemctl stop.
3. Manual stop is the requested desired state, not a failure.
4. HTTP failures: not detected by default; frozen-process test shows active service with timing-out API. Needs health checks / watchdog / external monitor.
