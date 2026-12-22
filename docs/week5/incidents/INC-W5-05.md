# INC-W5-05: wrong startup command

Date: 2026-12-22
Layer where it fails: (a) application import, (b) runc container init

## Symptom
Two variants, both started from the correct image with a wrong command after the image name (which replaces the image's `CMD`).

(a) `python -m uvicorn app.mian:app ...` (typo in the module name)
- `docker run` printed a container ID and no error.
- `docker ps -a`: `Exited (3)`. `.State.Error` was empty and `OOMKilled=false`.
- `docker logs`: `ERROR: Error loading ASGI app. Could not import module "app.mian".`

(b) `pythn -m uvicorn app.main:app ...` (typo in the program name)
- `docker run` printed a container ID, then
  `OCI runtime create failed: runc create failed: unable to start container process: error during container init: exec: "pythn": executable file not found in $PATH`.
- `docker ps -a`: `Created`. `ExitCode=127`. `docker logs` was empty.
- `.State.Error` held the full runc message.

## Detection
(a) The exit code and the logs. (b) The error printed by `docker run` itself, then `docker inspect` for `.State.Error`.

## Evidence
- (a): the application started, failed to import its module and exited with code 3. The logs name the module.
- (b): runc could not find the executable in the container's `PATH`, so nothing ever ran. The logs are empty, because there was no process to write them.
- The journal for (b) only showed containerd cleaning up a dead shim (`failed to read init pid file ... no such file`). That is a consequence of the init process never starting, not the cause.
- Restart policy `on-failure:3` on the broken command (a): Status=exited, RestartCount=3, ExitCode=3.

## Root cause
The command given to `docker run` named a module (a) or a program (b) that does not exist. Arguments after the image name replace `CMD`, so a typo there breaks a correct image.
In exec form there is no shell, so the program is looked up directly in `PATH` by runc.

## Fix
Remove the override and let the image's `CMD` run, or correct the typo. Verified with `api-t2`, which uses the image's own `CMD`.

## Verification
`api-t2` returns 200 on `/ready`, and predictions equal the systemd service's (`evidence/task2-parity.txt`).

## Prevention
- Do not override `CMD` in routine run commands. Keep the command in the image.
- After a build, run a smoke test: `docker run --rm IMAGE python -c "import app.main"`, then start the container and call `/ready`.
- Use a restart policy with a limit. A permanent configuration error cannot be fixed by restarting it.
- Watch the exit codes: 126 means found but not executable, 127 means not found.

## Wrong hypotheses and failed attempts
- I did not write predictions before running this one, so I have no record of what I expected.

## What to check first next time
1. `docker ps -a`: `Created` means the runtime could not start it. `Exited` means the application ran.
2. `Created`: `docker inspect -f '{{.State.Error}}'`. `Exited`: `docker logs 2>&1 | tail`.
3. `docker inspect -f '{{json .Config.Cmd}}'` to confirm the command that was actually used.
