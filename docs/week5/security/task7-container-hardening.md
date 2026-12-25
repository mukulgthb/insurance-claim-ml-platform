# Task 7: container hardening note

Date: 2026-12-25
Service: insurance-claim-ml-platform claims API (FastAPI, uvicorn, scikit-learn model)
Host: single EC2 instance, Docker 29.1.3, runc 1.4.0, cgroup v2

## Purpose

The Task 6 image ran the API as root with default capabilities and a writable
filesystem. If the API process were compromised, the attacker would start with
more access than the service needs. This note records what changed, where each
control lives, and the evidence that the service still works.

## Threat question used for each control

If code runs inside this process, what can it read, change, escalate to or
exhaust? Each control removes one of those answers.

## Before and after

| Area | Before (Task 6 image, default run) | After (hardened image and run flags) | Evidence |
|---|---|---|---|
| Process user | root, uid 0 | uid 10001 (app), nologin shell | `id` inside container |
| Linux capabilities | 14 default capabilities, CapEff a80425fb | none, CapEff 0000000000000000 | /proc/self/status |
| setuid / setgid files | 8 in the base image | 0, bits removed at build | find count 0 |
| Privilege gain through exec | allowed | blocked, NoNewPrivs 1 | /proc/self/status, setuid demo |
| Code and model files | owned by the same user that runs the service | root-owned, service user cannot write | write attempt: Permission denied |
| Root filesystem | writable | read-only, docker diff shows 0 changes | docker diff |
| Scratch space | writable root filesystem | tmpfs /tmp, 16 MB, noexec, nosuid | exec from /tmp: Permission denied |
| Syscall filter | Docker default profile | Docker default profile (Seccomp 2), unchanged | /proc/self/status |
| Memory | unlimited | 512 MiB, no swap | memory.max 536870912, memory.swap.max 0 |
| Process count | unlimited | 100 | pids.max 100 |
| CPU | unlimited | 1 core | cpu.max 100000 100000 |
| Base image | tag python:3.14-slim, which moves | pinned by digest sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 | tag had moved from f184ac05 before the pin |
| Network exposure | published on host | published on 127.0.0.1 only | -p 127.0.0.1:PORT:8000 |

## Where each control lives

Build time (Dockerfile): user and group 10001, root-owned application files,
setuid/setgid removal, pinned base digest, runtime-only requirements.

Run time (docker run flags, saved in scripts/run_hardened.sh): capability drop,
no-new-privileges, read-only root, tmpfs, memory, swap, pids, CPU, init process,
restart policy, localhost binding.

Capabilities, seccomp, read-only mounts and cgroup limits are properties of how
the process is started (the runtime spec). The image format has no field for
them, so the image cannot enforce them. A platform default or deployment
template has to apply them, and the flags are kept in the repository.

## Verification results

- Hardened container ready within seconds, health 200.
- Prediction for CLM-1001 (claim_amount 25000, policy_tenure_days 365,
  previous_claims 2, incident_delay_days 5): 0.3304143647147481, identical
  before and after the base digest changed.
- Non-root write to the code directory: Permission denied.
- Root with read-only root filesystem: Read-only file system.
- Execution from the noexec tmpfs: Permission denied.
- Setuid demonstration: without no-new-privileges the child gained euid 0 and the
  write succeeded; with the flag euid stayed 10001 and the write was denied.
- Memory limit: a 200 MB allocation inside a 64 MB container was killed, exit 137.
- Working container at 512 MiB limit used about 134 MiB with 4 processes.

## Findings during the work

- The first health check after the rebuild returned 000 because a fixed 3 second
  sleep was shorter than the startup time. The run script polls instead.
- My prediction that uvicorn would fail to start with all capabilities dropped
  was wrong. The service listens on port 8000, above 1024, and needs no
  capability.
- memory.swap.max reads 0 for --memory-swap 512m with --memory 512m. The flag is
  memory plus swap; the cgroup file holds swap only.

## Residual risks

1. Docker default seccomp profile only. No custom profile has been written.
2. The host user belongs to the docker-capable sudo and lxd groups, which are
   root-equivalent on the host. Container hardening does not protect the host
   from its own administrators.
3. No user namespace remapping. uid 10001 inside is uid 10001 on the host.
4. Image has not been scanned. Vulnerability scanning and the SBOM are Tasks 8 to 10.
5. The base digest will age. It needs a scheduled review and rebuild process.
6. Run flags are not enforced by the image. A team can start the image without
   them unless the platform applies them.
7. The model file mode is 664, inherited from the build host. Ownership is root,
   so the service user cannot write it, but the mode should be tightened.
8. Secrets are not handled. APP_ENV is the only environment value used.
9. The 16 MB tmpfs size and 512 MiB memory limit are measured guesses based on
   one idle service. They need review under load.
10. Published port forwarding rules (DNAT) were not inspected.

## Checklist before commit

- [x] Dockerfile builds from the pinned digest
- [x] Hardened run returns the expected prediction
- [x] Limits read back from cgroup files
- [x] Memory limit enforced (exit 137)
- [ ] scripts/run_hardened.sh executed end to end (syntax checked only)
