# Week 5, Task 3: Image layers, build cache and container lifecycle

Evidence: `docs/week5/evidence/task3-layers-cache-lifecycle.txt`.

## 1. Layers

An image is a stack of read-only layers. Each `RUN`, `COPY` or `WORKDIR` adds a layer holding the
files that changed. `ENV`, `EXPOSE` and `CMD` add only metadata.

- `insurance-api:v1-week5` has 9 filesystem layers: 4 from `python:3.14-slim`
  (Debian 88 MB, apt packages 4.79 MB, Python 43 MB, a 16 kB link layer) and 5 from the Dockerfile
  (`WORKDIR` 4.1 kB, lock file 12.3 kB, pip install 398 MB, `app` 32.8 kB, `artifacts` 20.5 kB).
- Almost all of the size is the dependency layer.

A running container's root filesystem is an overlayfs mount. Read from the container's
`/proc/<pid>/mountinfo`:

- `lowerdir`: 10 read-only snapshots. The leftmost one is a per-container init layer created by Docker
  (it contains `.dockerenv`, `dev`, and `etc/hostname`, `hosts`, `mtab`, `resolv.conf`). Then the 5 layers from
  the Dockerfile, then the 4 base layers.
- `upperdir`: the container's writable layer, one more snapshot.
- Snapshots live under `/var/lib/containerd/io.containerd.snapshotter.v1.overlayfs/snapshots/`, because this host uses
  the containerd image store with the overlayfs snapshotter.

A write to a file in a lower layer is copied up into the upper layer first. The lower layers are never modified.

## 2. The writable layer

- At first `docker diff api-t2` was empty. `PYTHONDONTWRITEBYTECODE=1` stops Python writing `__pycache__`.
- After `echo ... > /tmp/layer-test.txt` inside the container, `docker diff` showed `C /tmp` and `A /tmp/layer-test.txt`.
- The file was not visible from the host's `/tmp`, because the container has its own mount namespace.
- The same file was readable on the host as an ordinary file under the container's `upperdir`.
- Recreating the container (`docker rm -f`, then `docker run`) produced a new writable layer, and the file was gone.
  The image was not changed.

## 3. Build cache

Each instruction's cache key combines the parent layer, the instruction text and, for `COPY`, a checksum of the files.
If a key changes, that step and every later step reruns.

| Build | Result |
|---|---|
| Original build | 63.5 s, pip install 31.5 s |
| One line added to `app/main.py` | Base, `WORKDIR`, lock file and pip install `CACHED`. `COPY app` and `COPY artifacts` reran, 0.1 s each |
| `main.py` restored, rebuilt | Every step `CACHED`, because the content matched the earlier cached layer |

Reasons for the order in the Dockerfile:
- The lock file and install come before the app code, so code edits do not reinstall dependencies.
- `COPY artifacts` reran even though the model did not change, because its parent layer changed. That is cheap for 20 kB.

## 4. Container lifecycle
created --start--> running <--pause/unpause--> paused
|
stop (SIGTERM, wait 10 s, SIGKILL) / kill / process exits
v
exited --start--> running (same writable layer)
|
rm --> removed (writable layer deleted, image kept)
Observed on `alpine:3.22 sleep 600`:
- `docker create` made the container in state `created` with exit code 0. There was no process, `docker pause` failed with
  "is not running", and no cgroup folder existed under `/sys/fs/cgroup/system.slice/`. The cgroup scope is created at start.
- `docker pause` wrote 1 to the container's `cgroup.freeze` (it was 0 before and after `unpause`). The status showed `(Paused)`.
- `docker stop` took 10.18 s and the exit code was 137. SIGTERM was ignored, and Docker sent SIGKILL after the timeout.
  A process that is PID 1 in its own PID namespace gets no default action for a signal unless it installs a handler.
  `sleep` has none. SIGKILL cannot be caught or ignored.
- After the stop the cgroup folder no longer existed.
- After `docker start` on the same container, a file written earlier (`/root/f.txt`) was still there. A stopped container keeps its
  writable layer. Only `docker rm` deletes it.

## 5. Not tested yet

- Whether the API container stops quickly on `docker stop`. It should, if uvicorn is PID 1 and handles SIGTERM. This is Task 4.
- A deliberately bad Dockerfile order (app code copied before the install) to measure the cost of the cache miss.
- `docker build --no-cache`, and clearing the build cache (`docker builder prune`).
