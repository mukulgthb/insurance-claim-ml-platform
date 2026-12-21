# Week 5, Task 1: Docker architecture and application baseline

Host: ip-172-31-31-51, Ubuntu 26.04.1 LTS, kernel 7.0.0-1021-aws, 2 vCPU, 908 MiB RAM.
Evidence files are in `docs/week5/evidence/` (task1-*.txt).

## 1. Starting state

- The claims API runs as the systemd unit `insurance-api`, uvicorn on 127.0.0.1:8000, from the project `.venv` (Python 3.14.4).
- There was no Docker, no Dockerfile, no `.dockerignore` and no compose file in the repository.
- Memory is the main constraint. The host has 908 MiB and no swap at the start, and the API process uses about 167 MB resident. A 2 GB swap file (`/swapfile`, mode 600, in `/etc/fstab`) was added as a safety net for image builds. It is a safety net only, and the real fix for sustained load is a larger instance.
- The model artifact `artifacts/model.joblib` is ignored by git, so it exists only on this host. Its checksum is recorded in `task1-api-baseline.txt`. The Docker build context must include it even though `.gitignore` excludes it.

## 2. Docker installed

Installed from Ubuntu's packages: `docker.io` and `docker-buildx`.

| Component | Version | Note |
|---|---|---|
| Docker client and engine | 29.1.3 | API 1.52 |
| containerd | 2.2.2 | from `docker version` |
| runc | 1.4.0 | from `docker version` |
| Storage driver | overlayfs | containerd image store, not the older overlay2 |
| Cgroup driver / version | systemd / 2 | |

`docker info` leaves the containerd and runc version fields empty on this build. The versions above come from `docker version`.

I run Docker through `sudo`. Membership of the `docker` group is equivalent to root, because the socket (`/var/run/docker.sock`, `srw-rw---- root:docker`) controls the daemon. I will revisit this in the hardening task.

## 3. How a container starts

docker CLI --unix socket--> dockerd --gRPC--> containerd --> containerd-shim --> runc --> process


- The CLI only sends API requests to dockerd (PID 1095 on this host).
- dockerd handles images, networks and volumes, and delegates running containers to containerd (PID 745).
- containerd starts one `containerd-shim-runc-v2` per container. The shim stays alive as the container process's parent, so containers keep running if dockerd restarts.
- runc creates the namespaces, joins the cgroup, mounts the root filesystem and executes the command. Then runc exits.

Observed with `alpine:3.22 sleep`: the host PID was the shim's child, and the shim's parent was systemd (PID 1). The same process was PID 1 inside the container.

## 4. A container is a process with namespaces and cgroups

Namespaces control what a process sees. Cgroups control how much it can use.

Namespace comparison, host shell versus container process (identifiers read from `/proc/<pid>/ns/`):

| Namespace | Same as host? |
|---|---|
| pid, net, mnt, uts, ipc, cgroup | No, Docker gives each its own |
| user | Yes (4026531837) |
| time | Yes |

- Sharing the user namespace means UID 0 in the container is UID 0 on the host. `uid_map` inside the container read `0 0 4294967295`, which is no remapping. A container escape would land as real root. The hardening task addresses this with a non-root user and dropped capabilities.
- The cgroup namespace changes only how the path looks. Inside the container the cgroup path is `/`. On the host the same cgroup is `/system.slice/docker-<id>.scope`. Limits are enforced on the real folder.
- The cgroup tree is a filesystem under `/sys/fs/cgroup`. A cgroup is a directory, its control files appear automatically, a process joins by its PID being written to `cgroup.procs`, and a limit is a number written to a file such as `memory.max`.
- Test: `docker update --memory 100m --memory-swap 100m` changed `memory.max` from `max` to 104857600 and `memory.swap.max` to 0 with no restart. `docker stats` and `cat memory.current` showed the same figure (368 KiB).
- `pids.max` was 627 without being set. That is the systemd default task limit on the scope, not a Docker setting.

## 5. Failure signals to read in order

Exit code 137 means SIGKILL, which has three possible causes:

1. Kernel OOM kill, when the container exceeds `memory.max`.
2. `docker stop` timing out after SIGTERM and Docker sending SIGKILL.
3. A manual `docker kill` or `kill -9`.

Check `memory.events` (the `oom_kill` counter), `docker inspect` for `State.OOMKilled`, and the kernel log. The exit code alone does not identify the cause.

## 6. Baseline before containerizing

Responses from the systemd service on 127.0.0.1:8000 are in `evidence/task1-api-baseline.txt`:
`/health`, `/ready`, `/version`, `/predict` and `/v1/predict`, plus the model checksum. The container built in Task 2 must return the same prediction for the same input, and `/ready` must show the same model version.

The systemd service keeps port 8000. The container will be published on a different host port so both can run for comparison.

## 7. Open items

- Memory is tight. Watch `free -h` and swap use during builds.
- The docker group, user namespaces, read-only root filesystem and capabilities are deferred to the hardening task.
- `docker info` showed an empty Security Options line. I need to check seccomp and AppArmor status directly in the hardening task.

## 8. Assistance record

I ran every command myself on the host. The commands and the explanations of namespaces and cgroups were prepared with an AI assistant, who also corrected my first answers on the user namespace and on the cgroup path. The explanations above are in my words after working through the outputs.
