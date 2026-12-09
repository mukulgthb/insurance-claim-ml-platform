# Monitoring - Week 4 Task 7
scripts/health_monitor.py checks /health and /ready (optional synthetic /v1/predict), logs timestamped results, tracks consecutive failures in a state file, never restarts anything.
Config (env): MONITOR_BASE_URL, MONITOR_TIMEOUT_SEC, MONITOR_LATENCY_WARN_MS, MONITOR_FAILURE_THRESHOLD, MONITOR_STATE_FILE, MONITOR_INFERENCE.
Exit codes: 0 ok, 1 failure below threshold, 2 threshold reached.
Evidence: docs/evidence/week4-monitor.txt (healthy, stopped x3 -> exit 2, recovery reset, frozen process -> timeout).
Design notes: stdlib urllib instead of requests (no lock-file change); state file because each timer run is a fresh process.
Cron vs systemd timer vs continuous loop: (write your comparison; timers give journald logs and dependency/ordering control).
Limits: counts only what it can reach; does not prove inference correctness unless MONITOR_INFERENCE=1.
