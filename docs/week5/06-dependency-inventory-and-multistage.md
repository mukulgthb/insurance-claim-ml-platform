# Week 5, Task 6: Dependency inventory and multi-stage build

Evidence: `docs/week5/evidence/task6-multistage.txt`, `task6-stop-timing.txt`.
The full inventory is in `docs/week5/security/dependency-inventory.md`.

## 1. What changed

- `Dockerfile` is now multi-stage. The previous single-stage version is kept as `docs/week5/lab/Dockerfile.single-stage`.
- New: `requirements-runtime.txt` (24 pinned packages) and `requirements-dev.txt` (runtime plus 8 test packages).
- `requirements-lock.txt` is unchanged and remains the source of the pinned versions.

## 2. Why the lock cannot be installed directly

A requirements file is an install list, and pip installs every line. The lock holds the test tools and two packages nothing requires on Linux,
so installing it puts all of them in the image. Deleting them later does not help: Docker layers only add, so the bytes stay in the earlier layer
(demonstrated with a 50 MB file removed in a later `RUN`, and again with a builder stage that never copies it).

## 3. How the requirements files are made

intent resolve record split by purpose
┌───────────────┐ ┌──────────────┐ ┌───────────────┐
│ requirements │ ──► │ pip finds │ ──► │ freeze: exact │ ──► runtime pins (image)
│ .txt (ranges, │ │ versions and │ │ versions of │ ──► dev pins (tests, CI)
│ written by a │ │ all the │ │ everything │
│ developer or │ │ transitive │ │ installed │
│ data scientist)│ │ packages │ │ │
└───────────────┘ └──────────────┘ └───────────────┘


| Stage | What happens | Who or what does it |
|---|---|---|
| Intent | A person writes what the code needs, with version ranges, such as `fastapi>=0.115,<1` | Developer or data scientist |
| Split | The intent is divided by purpose: runtime in one file, test tools in another | A person decides |
| Resolve | pip chooses the newest versions that satisfy the ranges and adds every transitive package | pip |
| Record | `pip freeze` writes the exact versions of what was installed | A command |
| Use | The image installs the runtime pins. Tests and CI install the dev pins. | The Dockerfile, CI |

Resolving should happen in the same kind of environment where the code will run (same base image, Python and operating system), because the result depends on the platform.
When a model has been verified with specific versions, resolve with the old lock as a constraint (`-c`) so versions do not move.

For this project the lock already existed, so the files were derived from it instead:
1. Decide the roots: the seven runtime packages in `requirements.txt`.
2. Compute the closure of those roots from package metadata inside the image: 24 packages.
3. Copy the matching lines from the lock unchanged into `requirements-runtime.txt`. The dev file is `-r requirements-runtime.txt` plus the other 8 lines.
   `colorama` and `tzdata` are in neither file.

Checks: every runtime line is present in the lock; 55 tests pass from a clean container installing only the dev file.
The 24 names were typed into the script by hand, so a lock change would not update the files. A permanent script should compute the closure and
write both files in one run, and CI should compare them with the lock.
Not run: resolving from `runtime.in` and `dev.in` with the old lock as a constraint, to compare with these files.

## 4. The multi-stage Dockerfile

| Part | Purpose |
|---|---|
| `ARG BASE_IMAGE` used by both `FROM` lines | Both stages use the same Python and C library, because a virtual environment records the interpreter path |
| Stage 1 `builder`: `python -m venv --without-pip /opt/venv`, then `pip --python /opt/venv/bin/python install -r requirements-runtime.txt` | Installs only the runtime packages into one self-contained folder, with no pip inside |
| Stage 2: same base, `COPY --from=builder /opt/venv /opt/venv`, then `app` and `artifacts` | Only the finished environment crosses over. Builder leftovers are discarded. |
| `ENV PATH=/opt/venv/bin:$PATH` | `python` resolves to the virtual environment |
| `CMD` in exec form | Unchanged. Python is PID 1 and handles SIGTERM. |

Plain `pip` in the final image resolves to the base image's own pip, which does not see the virtual environment.
To list its packages use `pip --python /opt/venv/bin/python list`.

## 5. Results

- `/ready`, `/version` and both prediction endpoints match the baseline, including 0.3304143647147481, with the same model checksum.
- The virtual environment holds 24 packages. `import pytest` fails, and the runtime imports work.
- Sizes: package layer 398 MB to 377 MB, image 691 MB to 665 MB on disk, 158 MB to 152 MB content (about 3.8%).
  My estimate before building was about 16 MB, and the measured saving was larger.
  The four scientific packages are 93% of the runtime set, so a larger saving would need a design change.
- Stop time: one measurement showed 3.8 s with exit code 0. Six repeated runs took 0.82 to 0.85 s for the single-stage image and 0.71 to 0.78 s for the multi-stage image (`evidence/task6-stop-timing.txt`). The 3.8 s was not reproduced and its cause is not established; the host was using swap at the time.
- Break test: removing scipy or threadpoolctl stops the model from loading, and removing uvicorn stops the service from starting.

## 6. Known limits and open items

- The container runs as root. Task 7.
- `pip` from the base image is still in the image.
- `ldd`, the software bill of materials and the vulnerability scan are not done (Tasks 9 and 10).
- The README install instructions should mention the three requirements files.
- The pandas dependency (74 MB) exists only to build the request frame. Replacing it would need a parity test and is not part of this task.
- Test client note: the test run warned that FastAPI's test client with httpx is deprecated in favour of `httpx2`.
