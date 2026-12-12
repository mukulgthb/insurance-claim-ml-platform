# Engineering Handbook: DevOps, MLOps and System Design

Owner: Mukul Thakur
Started: Week 1 of the claims model-serving project
Status: living document (update after every task)
Suggested location in the repo: `docs/engineering-handbook.md`

---

## 0. How to use this document

This is a textbook, a decision log and a troubleshooting manual in one. It is written for revision: you should be able to open any chapter cold and rebuild the understanding and the commands.

**Three rules to keep it alive**

1. **After every task, add three things:** what I built, what broke (and the corrected mental model), and the decision I made with the reason.
2. **Link evidence, don't claim it.** Every "I verified X" points to a file in `docs/evidence/`.
3. **Mark uncertainty.** Write `UNVERIFIED` or `ASSUMPTION` beside anything not proven. Remove the mark only when you have evidence.

**Two lenses, used together**

| Lens | Question it asks | Output |
|---|---|---|
| DevOps (operate) | How do I run, observe, recover and change this safely? | Services, pipelines, runbooks, alerts, evidence |
| Architect (design) | Why this shape, what are the alternatives, what breaks first? | Components, contracts, trade-offs, decision records |

A design is not finished until both lenses are satisfied: the architect can explain it, and the operator can recover it at 3 a.m.

**Standing goal and how it is built**

The aim is an end-to-end engineer, architect and forward-deployed engineer: design systems at high level and low level, implement them in code and configuration, isolate every component as a failure, and troubleshoot it independently. It is built in iterations and depth layers, on one growing system (the claims platform), not in one pass.

| Loop step | Output |
|---|---|
| Design (HLD then LLD) | Component and data-flow diagrams, contracts, decision records; every HLD box has an LLD page that says what happens when it fails |
| Build | Code, configuration and tests written section by section, with less scaffolding each round |
| Break | A failure matrix row per component: how it fails, the caller's symptom, first layer to check, command, fix, detection and prevention |
| Diagnose | The layered method in chapter 14, with an elimination table and a negative test |
| Record | Decision log, incident write-up, handbook chapter, and a teach-back |

Proficiency ladder, used to judge progress honestly: 1 follow, 2 reproduce from a blank file, 3 diagnose a seeded failure from symptoms, 4 design for a new requirement with trade-offs, 5 teach and defend it. Planned system stages: current VM service, containers, AKS with gateway and secrets, observability and delivery, then a capstone with a cold requirement and a seeded failure. The first concrete artifact after the current learning round is the failure matrix for the current system.

**Document map**

| Part | Chapters |
|---|---|
| I. The journey | 1. Timeline of weeks 1 to 4, 2. The system and its layers |
| II. Fundamentals | 3. Python and the object model, 4. ML artifact lifecycle, 5. API contracts, 6. Linux services, 7. Networking, 8. TLS and mTLS, 9. Reliability, 10. Incident method |
| III. Design | 11. Design method, 12. Decision log, 13. Evolution path |
| IV. Reference | 14. Troubleshooting method and playbooks, 15. Command cheat sheet, 16. Checklists and templates, 17. Glossary |
| V. Growth | 18. Mistakes and corrected mental models, 19. Open loops, 20. Changelog |

---

# Part I. The journey

## 1. Timeline: how the project grew

One project, deepened from different perspectives each week. The same API appears every week, viewed through a new lens.

| Week | Lens | What was built | Key shift in thinking |
|---|---|---|---|
| 1 | Build | Synthetic claims dataset, scikit-learn pipeline, `training/train.py`, `app/model.py`, FastAPI `/health` and `/predict`, pytest, architecture and reasoning docs | A model is a file plus a contract, not a notebook |
| 2 | Language and OS | Python basics, `claims_report.py`, `inspect_model.py`, Linux notes | You cannot operate what you cannot read |
| 3 | Operate | Rebuilt on Ubuntu EC2: venv, locked dependencies, artifact generation, run Uvicorn, controlled incident (stopped process), evidence habit, `claim_id` design | Distinguish process, socket, port and HTTP health |
| 4 | Harden | systemd unit with env file and restart policy, networking and failure tests, TLS and mTLS labs, versioned API with adapters, readiness, monitor script, incident reports | Reliability is designed in layers, and each layer has its own failure signature |

**What stays constant:** synthetic data only, evidence for every claim, and "understand before executing".

**Where each week's evidence lives** (all under `docs/evidence/`):

| Topic | Files |
|---|---|
| Week 1 baseline | `health-*.txt`, `valid-*.json`, `invalid-*.json`, `training-output.txt`, `pytest-output.txt` |
| Week 3 | `week3-host-baseline.txt`, `week3-api-baseline.txt`, `week3-incident-stopped.txt`, `week3-incident-recovered.txt`, `week3-tests.txt` |
| systemd | `week4-systemd-baseline.txt`, `-config-change`, `-kill`, `-manual-stop`, `-wrong-path`, `-crash-loop`, `-frozen`, `-bad-config`, `-reboot` |
| Networking | `week4-network-baseline`, `-bind-loopback`, `-bind-all`, `-failures`, `-port-conflict`, `-firewall` |
| TLS | `week4-tls-labA-*`, `week4-tls-labB`, `week4-tls-labC` |
| API and readiness | `week4-api-tests`, `week4-api-live`, `week4-model-unavailable`, `week4-legacy-compat` |
| Monitoring | `week4-monitor` |

## 2. The system and its layers

### 2.1 What the system does

Given four facts about an insurance claim, estimate whether it needs manual review, and serve that estimate over HTTP. All data is synthetic. The model is a teaching artifact, not decision support.

### 2.2 The layer model (use this to debug anything)

```text
 CALLER
   |  DNS         name -> IP                          (curl exit 6)
   |  route       which interface / gateway           (network unreachable)
   |  TCP         is something listening, handshake   (exit 7 refused, 28 timeout)
   |  TLS         identity + encryption (HTTPS only)  (exit 35, 60; 56 for mTLS rejects)
   |  HTTP        path, method, status                (404, 405, 422; curl exit 0)
   |  application validation, business logic          (422, 500, 503)
   v
 MODEL ARTIFACT (joblib: pipeline + metadata)
```

Every failure belongs to exactly one layer. Name the layer first, then choose the tool.

### 2.3 Component map

```text
 training/train.py ---> artifacts/model.joblib + metadata.json     (offline, reproducible)
                                    |
                                    v
 systemd (PID 1) --> uvicorn --> FastAPI app
                                  |-- middleware: timing + logging
                                  |-- routes: /health /ready /version
                                  |           /predict (legacy) /v1/predict /v2/predict
                                  |-- schemas.py   (API contracts, Pydantic)
                                  |-- adapters.py  (API -> model feature dict)
                                  |-- model.py     (ModelService: load once, predict)
                                  `-- app.state.model_service (object or None)
```

### 2.4 Separation of concerns (the design backbone)

| Concern | Where it lives | Why separate |
|---|---|---|
| Training | `training/train.py` | Runs rarely, offline, produces an artifact |
| Model contract | `EXPECTED_FEATURES` in `model.py` and `FEATURES` in `train.py` | Must match the fitted pipeline exactly |
| API contract | `app/schemas.py` | Changes for callers' reasons |
| Translation | `app/adapters.py` | The one place API shape meets model shape |
| Inference | `ModelService.predict` | Shared by every route; no duplicated logic |
| Process management | systemd unit | Supervision independent of the code |
| Configuration | `/etc/insurance-api/insurance-api.env` | Config outside code and outside Git |

---

# Part II. Fundamentals

## 3. Python and the object model

### 3.1 Building blocks

| Concept | Example here | Meaning |
|---|---|---|
| Module / import | `from app.model import ModelService` | Reuse code from another file |
| List / dict / set | `EXPECTED_FEATURES`, request payload, `set(values)` | Ordered list; key-value lookup; unique unordered members |
| Function | `to_model_features(req)` | Pure transformation, no memory |
| Class / object | `ModelService`, `ClaimRequestV1` | Blueprint and a built instance |
| `self` | `self.pipeline` | The object a method is working on |
| `__init__` | `ModelService()` loads and validates | Constructor: an object either builds fully or raises |
| Inheritance | `class ClaimRequestV1(BaseModel)` | Reuse parent behaviour (validation) |
| Composition | `ClaimRequestV2.claimDetails: ClaimDetailsV2` | An object that has another object |
| Decorator | `@app.post(...)` | Register or wrap a function |
| Context manager | `@asynccontextmanager lifespan` | Code before `yield` at startup, after at shutdown |
| Exception | `raise HTTPException(503, ...)` | Stop and signal; caught or turned into a response |

### 3.2 Design rules that fell out of the code

1. **Construct valid objects or fail.** A half-built `ModelService` cannot exist, so a variable that holds one is trustworthy, or is `None`.
2. **Validate once, at the boundary.** After the schema, code assumes clean data.
3. **Functions for transformations, classes for things with a lifetime.**
4. **State in one variable.** `app.state.model_service` is the single source of truth for "is the model usable".
5. **One inference path, many front doors.** Versions differ in schema and adapter only.

### 3.3 Pydantic in one page

Pydantic turns a typed class into a validator. Constructing the object is the validation.

| Setting | Effect | Choice made |
|---|---|---|
| `strict=True` | No type coercion (`"5"` is not an int) | On: callers must be explicit |
| `extra="forbid"` | Unknown fields are errors | On: typos become visible |
| `Field(gt=0, le=...)` | Range rules | Used on every numeric field |
| `allow_inf_nan=False` | Rejects NaN and infinity | On for amounts |
| `pattern=` | Regular expression on strings | `claim_id`: `^[A-Za-z0-9_-]+$` |

Error shape (automatic 422): `{"detail":[{"type","loc","msg","input"}]}`. Assert on `loc` and `type`, not on message wording.

FastAPI reads the route's type hints: a `BaseModel` parameter is the request body; `response_model` validates and filters the output; the same models generate the Swagger docs.

## 4. ML artifact lifecycle

### 4.1 From data to a served prediction

```text
generate_data (seeded) -> split 80/20 (stratified) -> Pipeline.fit(train)
   -> evaluate on test -> save {pipeline, metadata} -> load once at startup -> predict_proba
```

### 4.2 What `fit()` learns

| Step | Learns | Stored as |
|---|---|---|
| `StandardScaler.fit` | one mean and one scale per feature | `mean_`, `scale_` |
| `LogisticRegression.fit` | one weight per feature plus an intercept | `coef_`, `intercept_` |

Scoring: `z = (x - mean) / scale`, `a = intercept + sum(w * z)`, `p = 1 / (1 + e^(-a))`. Hyperparameters (`max_iter`, `random_state`) are set before `fit`. Learned parameters come from the data.

### 4.3 Rules worth memorising

- Split first, then fit the scaler on training data only. A `Pipeline` enforces this.
- Labels in the synthetic data are noisy by design, so accuracy has a ceiling (about 0.8 here). It is not a bug.
- Metrics from synthetic data prove the pipeline works. They say nothing about real claims.
- The decision threshold (0.5) is a business choice, not a statistical fact. Untuned here.
- Feature order matters: wrong order gives a plausible but wrong score with no error. The service checks names and builds columns in `EXPECTED_FEATURES` order.
- Only `joblib.load` files you created: unpickling can run code.
- Record library versions in metadata. A pickle may behave differently under another scikit-learn.

### 4.4 When retraining is required

| Change | Retrain? |
|---|---|
| Add `claim_id`, rename an API field, add `/v1` | No: the model never saw it |
| New, removed or redefined feature, new units | Yes |
| Data distribution shifts | Evaluate, then probably yes |

### 4.5 Known gaps (state these, do not hide them)

- Training ranges (amount 1,000 to 100,000; tenure up to 3,650; previous claims up to 5; delay up to 60) are narrower than API limits. Out-of-range requests are extrapolated.
- The model version string is static. A retrained model can share a version name. A real lifecycle ties it to a data hash or commit.
- No validation split. Tuning would need one.
- `FEATURES` is defined in two files; a mismatch makes the service refuse to start (a feature, not a bug).

## 5. API contracts and validation

### 5.1 Contracts

| Route | Contract | Notes |
|---|---|---|
| `POST /predict` | legacy, unchanged | Rejects `claim_id` (extra field) |
| `POST /v1/predict` | flat; mandatory `claim_id` | Echoes `claim_id`, never sent to the model |
| `POST /v2/predict` | nested `claimId`, `claimDetails{...}`; camelCase response (assumption) | Same inference path |
| `GET /health` | liveness only | No model access |
| `GET /ready` | 200 or 503 | Reads model state |
| `GET /version` | app and model versions | |

### 5.2 Validation decisions

| Field | Rule | Reason |
|---|---|---|
| `claim_id` | 1 to 64 chars, `A-Za-z0-9_-` | Bounded, log-safe (extends the brief's "non-empty") |
| `claim_amount` | > 0, up to 1,000,000, finite | Money must be positive and real |
| `policy_tenure_days` | >= 1 | Zero-day tenure treated as invalid (deviates from the brief) |
| Types | strict | No silent conversions |
| Unknown fields | forbidden | Catch typos |
| Missing features | never defaulted | Zero is a valid value, so a default invents data |

### 5.3 Status code guide

| Code | Meaning | Here |
|---|---|---|
| 200 | OK | Valid prediction |
| 404 | Unknown path | `/v1/nothing` |
| 405 | Path exists, method not allowed | `GET /predict` |
| 422 | Understood, content invalid | Validation errors, including malformed JSON under FastAPI defaults |
| 400 | Request could not be understood | Not used by default FastAPI validation |
| 500 | Unexpected server error | Inference exception |
| 503 | Dependency unavailable | Model not loaded |

### 5.4 Versioning

- **Breaking change:** previously valid requests or responses stop working or change meaning (new required field, removed or renamed field, tighter types). With `extra="forbid"`, even an added optional field breaks old strict clients.
- **Safe path:** add a new versioned route, keep the old one, test equivalence, deprecate with notice and traffic measurement, then remove.
- **Contract tests** encode the agreed shape so breaking changes fail in CI.

## 6. Linux service management (systemd)

### 6.1 Concepts

- systemd is PID 1. It supervises units. A service is one unit type. Targets are groups used as boot milestones (`multi-user.target`).
- A service must stay in the foreground for `Type=simple`.
- `After=` orders. `Wants=` and `Requires=` pull in. `WantedBy=` (in `[Install]`) decides what `enable` hooks into.

### 6.2 The unit file, annotated

| Directive | Purpose | Failure signature if wrong |
|---|---|---|
| `Description=` | Label in status and journal | none |
| `After=network.target` | Ordering only | none for loopback |
| `StartLimitIntervalSec=60`, `StartLimitBurst=5` | Stop crash loops. In `[Unit]` | `Start request repeated too quickly` |
| `Type=simple` | Main process is `ExecStart` | "active" even if not ready |
| `User=`, `Group=` | Non-root identity | `217/USER` |
| `WorkingDirectory=` | cwd; makes `app.main` importable | `200/CHDIR`, or `No module named app` |
| `EnvironmentFile=` | `KEY=value` config, non-secrets | fails to start if missing |
| `ExecStart=` | Absolute path, no shell | `203/EXEC` |
| `Restart=on-failure` | Restart on non-zero exit, signal kill, timeout | not on clean exit or `systemctl stop` |
| `RestartSec=3` | Delay between restarts | tune with the start limit |
| `NoNewPrivileges=yes`, `PrivateTmp=yes` | Basic hardening | |
| `WantedBy=multi-user.target` | `enable` creates a symlink in `multi-user.target.wants/` | does not start at boot |

**Math check:** `RestartSec x StartLimitBurst` must fit inside `StartLimitIntervalSec`, or the limit never trips (at 20 s spacing only about 3 starts fit in 60 s).

### 6.3 Commands and semantics

| Action | Meaning |
|---|---|
| `start` vs `enable` | Now vs at boot (`enable --now` does both) |
| `daemon-reload` vs `restart` | Re-read unit files vs restart the process. Unit edit needs both. Env-file edit needs only `restart` |
| `reset-failed` | Clear a start-limit failure |
| `systemctl edit` / drop-in | Override part of a unit without editing the original; remove with `revert` or delete the drop-in |
| `systemctl cat/show/status` | Loaded text / resolved properties / state plus recent log |
| `journalctl -u NAME -f` | Follow logs live |

**Why the venv's `python` works without activation:** it finds `pyvenv.cfg` beside itself and configures its own package paths. Activation only edits your shell's `PATH` and prompt.

### 6.4 Scenario results (evidence in `week4-systemd-*.txt`)

| Scenario | Observed | Lesson |
|---|---|---|
| SSH disconnect | service independent of session | service belongs to systemd, not your login |
| `kill -9` | new PID about 3 s later, `NRestarts` +1 | signal kill counts as failure |
| `systemctl stop` | stays stopped | manual stop is desired state |
| Wrong path | `203/EXEC`, retries, start limit | unit problem, not app problem |
| `/bin/false` loop | 5 x `status=1/FAILURE`, then limit | limit protects the host |
| `kill -STOP` | status stays `active (running)`, curl exit 28 | systemd supervises processes, not behaviour |
| Bad `LOG_LEVEL` | `status=2/INVALIDARGUMENT` (Uvicorn rejects) | config is part of the release |
| Reboot | enabled service started on its own | `enable` matters |

### 6.5 Why systemd and not a script

A script starts a process once. systemd also tracks, restarts, orders, logs, limits and controls it uniformly.

### 6.6 Limits of this unit (own them)

No health check or watchdog, no readiness gate, runs as the login user not a dedicated account, minimal sandboxing, no resource limits, no reload. Candidates: `Type=notify` with `WatchdogSec=`, `ProtectSystem=strict`, `MemoryMax=`, a dedicated service account. `systemd-analyze verify` lints a unit; `systemd-analyze security` scores its sandboxing.

## 7. Networking

### 7.1 Addressing on the host

Interface `lo` (127.0.0.1) and `ens5` (private IP, VPC subnet, default gateway = VPC router). The public IP is NAT-ed outside the instance and does not appear in `ip addr`. Routing uses longest-prefix match; `default via` is the catch-all.

### 7.2 Process, socket, port

- **Process:** running code.
- **Socket:** IP + port + protocol, owned by a process (`ss -lntp`).
- **Port:** just a number.
- A process can exist without a socket (crashed in startup), and a port can be held by the wrong process.

### 7.3 Bind address vs exposure

| Bind | Reachable from | Result in tests |
|---|---|---|
| `127.0.0.1` | this host only | private IP: refused (exit 7) |
| `0.0.0.0` | any local interface | private IP: 200 |

Exposure needs both the bind address and the firewall or security group to allow it. Port 8000 was never opened publicly.

### 7.4 Refused vs timeout vs TCP vs HTTP

| Symptom | Meaning |
|---|---|
| Refused (exit 7, instant) | Host answered, nothing listening (closed port, wrong bind) |
| Timeout (exit 28) | Packets dropped or no answer (firewall DROP, dead route, frozen process) |
| `nc -vz` success | TCP handshake only |
| HTTP 200 | Application answered |

A frozen process still completes the TCP handshake (the kernel queue answers), so only an HTTP check can see it.

### 7.5 curl exit codes

| Code | Meaning | Seen |
|---|---|---|
| 0 | Completed (HTTP error may still occur) | 404, 405, 422 |
| 6 | Cannot resolve host | `nosuchhost.invalid` |
| 7 | Connection failure | wrong port, stopped service |
| 22 | HTTP error with `--fail` | 404 with `--fail` |
| 28 | Timeout | DROP rule, frozen process |
| 35 | TLS connection error | |
| 52 | Empty reply | plain HTTP to TLS port |
| 56 | Receive failure | mTLS rejected after handshake |
| 60 | Certificate verification failure | untrusted CA, name mismatch |

### 7.6 Safe firewall experiment

```text
sudo iptables -I INPUT -i lo -p tcp --dport 8000 -j DROP      -> exit 28
sudo iptables -D INPUT -i lo -p tcp --dport 8000 -j DROP      (always remove the rule)
-j REJECT --reject-with tcp-reset                             -> exit 7 immediately
```

Scoped to loopback and one port so SSH is never at risk.

### 7.7 Port conflict

`address already in use` (errno 98). Find the owner with `sudo ss -lntp 'sport = :8000'`.

## 8. TLS and mutual TLS

### 8.1 Why TLS exists

Three threats: eavesdropping (fix: encryption), tampering (integrity), impersonation (authentication). Encryption without authentication protects a conversation with an impostor.

### 8.2 Key ideas, in order

1. **Asymmetric crypto:** a private key (secret) and a public key (shared). Signatures prove possession of the private key.
2. **Symmetric crypto:** fast shared-key encryption for the data. TLS uses asymmetric methods to agree a fresh key, then symmetric for bulk data. TLS 1.3 uses ephemeral key exchange (forward secrecy).
3. **Certificate:** a public key plus an identity, signed by a CA. It contains no secrets. The server also proves it holds the matching private key during the handshake.
4. **CSR:** generated by the server owner: public key plus requested name, signed with the private key. The CA never sees the private key.
5. **Chain of trust:** root (self-signed, in the truststore) signs intermediates, which sign the leaf. The server sends leaf plus intermediates. Clients validate up to a root they already trust.
6. **Truststore:** the roots a party accepts. `--cacert` replaces trust for one request.
7. **Name check (SAN):** a trusted signature does not mean "right server". The name used must appear in the SAN. Wildcards cover one label only. IP addresses need IP SAN entries.
8. **SNI:** the hostname sent in the ClientHello so a server with many certificates can pick one.
9. **mTLS:** the server also requests and validates a client certificate against its own client-CA truststore. This proves the caller's cryptographic identity, not that the call is authorised.

### 8.3 Handshake (TLS 1.3, simplified)

```text
ClientHello (versions, ciphers, SNI, key share)
ServerHello (key share)              -> session keys derived on both sides
Certificate + CertificateVerify + Finished   (encrypted)
client verifies chain, dates, SAN, signature -> Finished
HTTP request/response (encrypted)
```

TLS failures occur before any HTTP status exists, hence curl exits 35, 56 or 60 rather than a 4xx.

### 8.4 Termination patterns

| Pattern | Proxy behaviour | Consequence |
|---|---|---|
| Termination | Decrypts, forwards plain HTTP | Backend segment is readable |
| Re-encryption | Decrypts, opens new TLS to backend | Can inspect and route; backend needs a certificate; proxy needs backend CA |
| Passthrough | Forwards encrypted TCP | No path routing or WAF |

For each hop ask: protocol, who presents a certificate, who verifies it, which truststore holds the CA. Client authentication happens at the hop that terminates. A healthy `/health` proves one path, not mTLS enforcement and not inference.

### 8.5 Lab results

| Lab | Result | Evidence |
|---|---|---|
| A: public cert | TLS 1.3, AES-256-GCM, 4-link chain, 90-day leaf, SAN covers apex and wildcard; `Verification: OK` proves chain and name, not who the organisation is | `week4-tls-labA-*` |
| B: local HTTPS | no CA trust: 60; with `--cacert`: 200; IP SAN: 200; name not in SAN: 60; `-k`: 200 (diagnosis only); plain HTTP: 52 | `week4-tls-labB.txt` |
| C: mTLS | no client cert: 56; untrusted client CA: 56; valid: 200; hostname mismatch: 60; server not trusted: 60 | `week4-tls-labC.txt` |

Hygiene: lab keys live outside the repo (`~/tls-lab`); `.gitignore` blocks `*.key`, `*.pem`, `certs/`.

### 8.6 Workplace flow (sanitised, UNVERIFIED until checked)

caller platform -> NSG -> Application Gateway -> Kubernetes LoadBalancer -> inference Pod. For each hop record: protocol, TLS end, server identity, client auth, truststore holder. Mark unknowns. See `docs/tls-and-mtls.md`.

### 8.7 Worked example: how a client reaches the Application Gateway front end

Setting: a client (an integration server or an engineer's laptop) calls `https://<front-end-hostname>/...`. The gateway's certificate was requested for that hostname. Only the gateway presents a certificate (one-way TLS). No client certificate is involved.

**How the certificate got there (done once, in advance):**

```text
1. Owner generates a private key (stays with the owner or in a key vault)
2. Owner generates a CSR from that key: public key + hostname + a signature made with the private key
3. CSR goes to the CA team with the required details
4. CA returns: server (leaf) certificate, intermediate certificate(s), root certificate
5. Leaf + intermediate(s) + the private key are loaded into the gateway listener (typically as a PFX);
   chain order inside: leaf first, then intermediate(s), root optional
```

The private key is never inside the CSR or any certificate. The CSR carries the public key (derived from the private key), and the leaf certificate carries that same public key. The intermediate and root certificates belong to the CA's hierarchy.

**What happens on each call (per connection):**

```text
STEP 0   DNS: client resolves <front-end-hostname> to the gateway's address
STEP 1   TCP handshake to port 443          SYN -> SYN+ACK -> ACK
         (if the allow-list or NSG blocks the client's address, it stops here:
          timeout, no TLS ever starts)

STEP 2   TLS 1.3 handshake
         Client -> Gateway   ClientHello
                               TLS versions, cipher suites,
                               SNI = <front-end-hostname>,
                               client's ephemeral key share
         Gateway -> Client   ServerHello
                               chosen cipher, gateway's ephemeral key share
                               (both sides can now compute the same session keys)
                          ---- everything from here on is encrypted ----
         Gateway -> Client   EncryptedExtensions
         Gateway -> Client   Certificate
                               leaf + intermediate(s)       <- the chain you configured
         Gateway -> Client   CertificateVerify
                               signature made with the gateway's PRIVATE KEY
                               (proves the gateway really holds it)
         Gateway -> Client   Finished
         Client checks       chain to a root in ITS truststore, dates,
                             SAN matches the hostname, signature valid
         Client -> Gateway   Finished
                               (no client certificate is sent in this setup)

STEP 3   Encrypted HTTP request: POST /..., payload
         Gateway terminates TLS here, applies its rules, then forwards to the backend
         on a SEPARATE connection, with its own protocol choice (HTTP or a new TLS session)
STEP 4   Response travels back the same way
```

**Who contributes what:**

| Party | Contributes | Decides |
|---|---|---|
| Client | Hostname (SNI), ephemeral key share, its truststore | Whether to trust the gateway |
| Gateway | Certificate chain, proof of the private key, its ephemeral key share | Which certificate to present (by SNI), which parameters to use |
| CA | Signed the certificates in advance; not present in the handshake | |

**What fails where:**

| Symptom | Step | Likely cause |
|---|---|---|
| Timeout, TLS never starts | 1 | Network path, NSG or allow-list blocks the client |
| `unable to get local issuer certificate` | 2 | Client lacks the root, or the gateway is not sending the intermediate |
| Name mismatch | 2 | Hostname used is not in the SAN |
| Certificate expired | 2 | Past `notAfter` |
| Handshake failure before certificates | 2 | No common TLS version or cipher suite |
| 403 or a WAF block | 3 | Past TLS, rejected at HTTP |
| 502 or 504 | 3 or 4 | Gateway cannot reach or trust the backend |

**What success proves and does not prove:** the handshake completed and the gateway's certificate is trusted by that client. It does not prove client authentication (none is requested), backend encryption, or inference health. An allow-list is identity by network location, not by cryptography.

**Bundle order, two different jobs:**

| Job | Order matters? | Order |
|---|---|---|
| Chain a server presents (server cert file, PFX) | Yes: the first certificate must match the private key | leaf, then intermediate(s), root optional |
| Trust bundle (CAs a party accepts) | Not for the logic | any, keep it consistent |

A root-first file (`cat root.crt intermediate.crt server.crt`) is wrong for the server-presented chain and fails with a key mismatch. Which gateway option holds a given root decides what that root is for: a trusted-root setting on backend HTTP settings means "gateway trusts the backend"; a trusted client CA chain in an SSL profile means "gateway verifies clients".

### 8.8 Cipher suites

A cipher suite is the agreed bundle of algorithms for the protected connection. In TLS 1.3 the name lists two things:

| Part of `TLS_AES_256_GCM_SHA384` | Meaning |
|---|---|
| `AES_256_GCM` | The bulk cipher: AES with a 256-bit key in GCM mode. It is an AEAD cipher, so it encrypts and authenticates each record |
| `SHA384` | The hash used inside the key-derivation function (HKDF) |

Other TLS 1.3 suites: `TLS_AES_128_GCM_SHA256`, `TLS_CHACHA20_POLY1305_SHA256`. In TLS 1.3, key exchange and the certificate signature algorithm are negotiated separately, through the `supported_groups` extension (for example x25519, secp256r1) and the `signature_algorithms` extension (for example `ecdsa_secp256r1_sha256`). In TLS 1.2 a suite name bundles everything, for example `ECDHE-RSA-AES256-GCM-SHA384` (key exchange, authentication, cipher, hash).

The client lists suites in its preference order in the ClientHello, and the server picks one it also supports. If there is no overlap, the handshake fails before any certificate is exchanged. Inspect them with `openssl ciphers -v -tls1_3` and `openssl s_client -brief`.

### 8.9 Ephemeral key shares and how both sides compute the same key

An **ephemeral key share** is the public half of a temporary Diffie-Hellman key pair, created fresh for one connection and discarded afterwards.

```text
client:  secret a  ->  public A      (sent in ClientHello)
gateway: secret b  ->  public B      (sent in ServerHello)

client computes   shared = f(a, B)
gateway computes  shared = f(b, A)       -> the same value on both sides
an eavesdropper who sees A and B cannot compute it
```

**Toy example with small numbers (real systems use elliptic curves):** public numbers p = 23, g = 5.

| Step | Client | Gateway |
|---|---|---|
| Chooses a secret | a = 6 | b = 15 |
| Computes and sends the public value | A = 5^6 mod 23 = 8 | B = 5^15 mod 23 = 19 |
| Computes the shared secret | B^a mod 23 = 19^6 mod 23 = 2 | A^b mod 23 = 8^15 mod 23 = 2 |

Both get 2, because (g^a)^b = (g^b)^a. Recovering a from A is the discrete-logarithm problem, which is infeasible at real sizes.

**From shared secret to session keys.** The shared secret is not used directly as the encryption key. Both sides feed it, together with a hash of all handshake messages so far (the transcript), into HKDF, which derives separate keys and IVs: one set for each direction, first for the handshake and then, after Finished, for application data.

**Why it is ephemeral.** The keys come from throwaway values, so a later theft of the gateway's long-term private key cannot decrypt recorded traffic (forward secrecy). The long-term key is used only to sign.

**Why an attacker in the middle cannot simply do two exchanges.** `CertificateVerify` is a signature, made with the certificate's private key, over the transcript, which includes both key shares. The client verifies it with the public key from a certificate it validated through its truststore. An attacker without the private key cannot produce that signature.

**EncryptedExtensions.** Once ServerHello has been exchanged, both sides can derive the handshake keys, so everything after it is encrypted. EncryptedExtensions is the first encrypted message. It carries extensions not needed to establish keys, for example the selected application protocol (ALPN, such as `h2` or `http/1.1`) and server parameters, so they are protected. In TLS 1.2 such details travelled in the clear.

**Hands-on (lab host):**

```bash
mkdir -p ~/tls-lab/dh && cd ~/tls-lab/dh
openssl genpkey -algorithm X25519 -out a.key && openssl pkey -in a.key -pubout -out a.pub
openssl genpkey -algorithm X25519 -out b.key && openssl pkey -in b.key -pubout -out b.pub
openssl pkeyutl -derive -inkey a.key -peerkey b.pub | sha256sum    # client side
openssl pkeyutl -derive -inkey b.key -peerkey a.pub | sha256sum    # gateway side: identical
python3 -c "p,g,a,b=23,5,6,15;A,B=pow(g,a,p),pow(g,b,p);print(A,B,pow(B,a,p),pow(A,b,p))"
openssl ciphers -v -tls1_3
```

The two hashes match, and the Python line prints `8 19 2 2`. The `openssl ciphers -v -tls1_3` output lists each TLS 1.3 suite with `Kx=any Au=any`, which shows that key exchange and authentication are negotiated separately from the suite. (Note: `openssl ciphers -v 'TLSv1.3'` does not work, because TLS 1.3 suites are not selected through the cipher-string syntax; use `-tls1_3`.)

## 9. Reliability: health, readiness, monitoring

### 9.1 Liveness vs readiness

| Probe | Question | Used for |
|---|---|---|
| `/health` | Is the process answering? | restart decisions |
| `/ready` | Can it do its job now? | traffic routing |

Keep liveness lightweight. If liveness depended on the model, a model fault would cause restarts that cannot fix it.

### 9.2 Failure matrix (verified)

| State | Health | Ready | Predict |
|---|---|---|---|
| Operational | 200 | 200 | 200 |
| Process stopped | no response | no response | no response |
| Model unavailable | 200 | 503 | 503 |
| Invalid input | 200 | 200 | 422 |
| Unexpected inference error | 200 | may be 200 | 500 (tests only) |
| Unresponsive | timeout | timeout | timeout |

### 9.3 Questions with answers to defend

- **Can health success guarantee inference?** No: model-unavailable returns health 200.
- **Can systemd detect HTTP 500 or a frozen app?** Not by itself. It sees process existence. Needs a probe, watchdog or external monitor.
- **Should dependency failure always trigger restart?** No. A missing artifact will not be fixed by restarting; repeated restarts mask the cause and hit start limits.
- **Kubernetes mapping:** `/health` as liveness probe, `/ready` as readiness probe, a startup probe for slow model loads.

### 9.4 The monitor script

`scripts/health_monitor.py` (stdlib only): checks health and readiness, optionally one synthetic inference, logs timestamps, measures latency, counts consecutive failures in a state file (each timer run is a new process), exits 0, 1 or 2, never restarts anything. Config by environment variables.

## 10. Incident method (RCA)

### 10.1 Loop

```text
Observe -> name the layer -> hypothesise -> test with one command -> fix -> verify the original symptom -> prevent
```

### 10.2 Reading logs

1. Anchor the time and what changed just before.
2. Find the first error, not the last.
3. Identify the writer: `systemd[1]` (supervisor), `python[PID]` (app), kernel.
4. Classify: failed to start, failed while running, running but wrong.
5. Correlate sources (journal, access lines, resource use).
6. Form a hypothesis, test with one command, then change something.

Status triage:

| Journal shows | Meaning |
|---|---|
| `status=203/EXEC` | Unit or path problem; app never ran |
| `status=200/CHDIR`, `217/USER` | Directory or user problem |
| `status=1/FAILURE` after Python lines | App crashed; read the traceback upward |
| `status=2/INVALIDARGUMENT` | Bad command-line argument (here: log level) |
| `Address already in use` | Port conflict |
| OOM or `Killed` in kernel log | Memory pressure (small instances) |
| 5xx in access lines | App error; match traceback by timestamp |

Traceback: read the last line first, then work upward.

### 10.3 Incident catalogue

| ID | Symptom | Root cause (this project) | Key evidence |
|---|---|---|---|
| INC-001 | API unavailable | kill or deliberate stop | `week4-systemd-kill`, `-manual-stop` |
| INC-002 | localhost works, remote fails | loopback bind | `week4-network-bind-*` |
| INC-003 | TLS verification fails | CA not in truststore, name not in SAN | `week4-tls-labB` |
| INC-004 | invalid consumer payload | contract violation, 422 | `week4-legacy-compat` |
| INC-005 | health works, inference fails | model artifact missing | `week4-model-unavailable` |
| INC-006 | repeated restarts | bad exec, bad args, start limit | `week4-systemd-crash-loop`, `-wrong-path`, `-bad-config` |
| INC-007 | legacy consumer breaks | breaking schema change | `week4-legacy-compat` |

Each report records: expected and observed, hypothesis, commands, logs, root cause, resolution, recovery validation, prevention, and failed attempts.

---

# Part III. Design

## 11. A design method you can reuse on any project

Work through these in order. Code comes last.

| Step | Question | Output |
|---|---|---|
| 1. Purpose | Who uses it, for what decision, with what consequence of being wrong? | One-sentence problem, explicit non-goals |
| 2. Inputs and bad inputs | What can arrive? What can go wrong with it? | Schemas, validation rules, error codes |
| 3. Data and state | What is stored, where, how long, who owns it? | Data model, lifecycle, single source of truth per state |
| 4. Components and contracts | What are the pieces and what is promised between them? | Component map, interface definitions |
| 5. Flows | Happy path, then every failure path | Sequence diagrams, failure matrix |
| 6. Non-functional | Latency, throughput, availability, security, cost, compliance | Targets with numbers |
| 7. Operations | Deploy, observe, recover, change, hand over | Runbooks, SLOs, alerts, rollback |
| 8. Decisions | What did I choose, what did I reject, why? | Decision records |
| 9. Evolution | What breaks at 10x, and what is the next step? | Roadmap with triggers |

**Worked example (this project):**

1. Purpose: estimate manual review need; wrong answers must not trigger payouts. Synthetic only.
2. Bad inputs: missing, negative, wrong type, unknown field, empty ID. Result: strict Pydantic, 422.
3. State: one model object, loaded once, or `None`. Result: `app.state.model_service`.
4. Contracts: three API versions, one model contract, an adapter between.
5. Failure paths: model missing, process stopped, frozen, bad config. Result: matrix in section 9.
6. Non-functional: loopback by default, non-root, no secrets in files, start limits.
7. Operations: systemd, env file, journal, monitor script, runbooks, incident reports.
8. Decisions: chapter 12.
9. Evolution: chapter 13.

## 12. Decision log

Format: context, decision, alternatives, consequences, status. Add a new row for every real decision.

| ID | Date | Decision | Why | Alternatives | Consequence / revisit |
|---|---|---|---|---|---|
| D-01 | W1 | Synthetic data only | Safe, reproducible | Public dataset | Metrics prove pipeline only |
| D-02 | W1 | Pipeline: scaler + logistic regression | Simple, inspectable, probabilities | Tree models | Revisit if baseline shows a weakness |
| D-03 | W1 | Artifact generated, not committed | Binary, environment-bound | Commit it, registry | Rebuild needed on new host |
| D-04 | W1 | Load model once at startup | Avoid per-request cost | Load per call | State must be managed |
| D-05 | W4 | Strict types and `extra="forbid"` | Explicit callers, visible typos | Coercion, ignore extras | Adding a field is breaking for old clients |
| D-06 | W4 | Keep `/predict`, add `/v1` and `/v2` | Compatibility | Change in place | Three contracts to maintain |
| D-07 | W4 | `policy_tenure_days >= 1` | Zero-day tenure treated invalid | Brief said non-negative | Confirm with mentor |
| D-08 | W4 | Fourth config variable `APP_HOST` | One-line bind comparison | Hardcode host | Confirm with mentor |
| D-09 | W4 | `/health` liveness only, `/ready` for model | Avoid pointless restarts | Health checks model | Old health body changed |
| D-10 | W4 | `Restart=on-failure` with start limits | Recover crashes, stop loops | `always` | Frozen processes still undetected |
| D-11 | W4 | Env file for non-secrets only | Simple, visible | Secrets in env | Secrets need credentials or a secrets manager |
| D-12 | W4 | Monitor uses stdlib and never restarts | No dependency change; report, don't act | `requests`, auto-restart | Revisit with alerting |
| D-13 | W4 | Docker and golden images deferred | Brief excludes this week | Containerise now | See chapter 13 |
| D-14 | W4 | V2 response in camelCase | Matches V2 request | snake_case | Assumption, confirm |
| D-15 | W4 | Bad `LOG_LEVEL` crashes rather than falling back | Config errors should be loud | Silent default | Revisit |

## 13. Evolution path: from one VM to a multi-team platform

State what exists, what is design only, and the trigger for each step.

| Stage | Shape | Added capability | Trigger to move on |
|---|---|---|---|
| 0 | Laptop / notebook | Experimentation | Others need the result |
| 1 (current) | One VM, systemd, venv | Supervised service, env config, monitor | Rebuilds are slow or inconsistent |
| 2 | Container image on the same VM | Reproducible runtime, rollback by tag | More than one service or host |
| 3 | Orchestrated (Kubernetes) | Probes (`/health`, `/ready`), rolling updates, scaling | Multiple teams, higher availability |
| 4 | Shared platform | Central base image, registry, signing, admission policy, model registry, CI/CD, observability | Many products and lines of business |

### 13.1 Mappings you already understand

| Today | Later equivalent |
|---|---|
| `systemd Restart=` | Kubernetes restart policy plus liveness probe |
| `/ready` | Readiness probe (traffic gating) |
| `EnvironmentFile` | ConfigMap and Secret |
| `deployment/systemd/*.service` | Deployment manifest |
| `scripts/health_monitor.py` | Prometheus blackbox probe or synthetic check |
| journal | Central log pipeline |
| `ModelService` artifact load | Model registry pull with checksum |

### 13.2 Shared base image idea (design only, not implemented)

Layers: hardened base (platform and security) -> ML serving image with pinned shared stack and standard health and logging (platform) -> product image (each team). A CVE fix means rebuilding the base, then cascading rebuilds. Enforcement matters more than the image: signed images, admission checks, private registry, scheduled rebuilds, SBOMs. Runtime hardening (non-root, read-only filesystem, dropped capabilities, no new privileges, resource limits) belongs in a shared deployment template. Model artifacts are a separate supply chain needing hashes and provenance. Image hardening does not replace access control between teams.

### 13.3 Multi-team serving: questions to answer before building

1. Tenancy: shared service with tenant IDs, or isolated deployments per line of business?
2. Authentication and authorisation per team and per product (mTLS identity plus a policy decision point).
3. Model registry: versions, approval workflow, rollback.
4. Data boundaries: which team's data may a model see?
5. Quotas and cost attribution per team.
6. SLOs and who is paged.
7. Audit: who called what model version with which input hash.

---

# Part IV. Reference

## 14. Troubleshooting method and playbooks

The method comes first, the symptom table after it. Never guess a cause. Walk the request path one layer at a time, and let each layer's command rule that layer in or out.

### 14.1 Step 1: pin down the symptom

Write five lines before touching anything.

| Question | Why it matters |
|---|---|
| What exactly fails, and what is the exact error text? | The wording often names the layer |
| Who and what is affected? | One caller, one pool, or everything |
| Since when? | Gives the time window to compare against |
| What changed? | Shrinks the search to the part the change touched |
| What was the last known good state? | Everything proven good in that state is already ruled out |

### 14.2 Step 2: walk the layers bottom-up

Stop at the first layer that fails. Anything above it is meaningless until it passes.

| Layer | Question | One command | A pass looks like | Typical failure |
|---|---|---|---|---|
| 1. Name | Does the name resolve to the right address? | `dig +short NAME` or `getent hosts NAME` | Expected IP | curl 6 |
| 2. Route and reach | Can packets get there? | `ping`, or go straight to layer 3 | Reply, or TCP connects | Timeout (curl 28): DROP rule, routing |
| 3. Port and socket | Is something listening, on the right address? | `ss -ltnp` on the target; `nc -vz HOST PORT` from the caller | Port open, bound to the expected address | curl 7: nothing listening, or bound to 127.0.0.1 only |
| 4. TLS chain | Is the handshake valid? | `openssl s_client -connect HOST:PORT -servername NAME -CAfile root.crt` | `Verify return code: 0 (ok)` | Verify errors, see 14.3 |
| 5. TLS name and dates | Does the name match, and is it in date? | `openssl x509 -noout -subject -dates -ext subjectAltName` | SAN contains the name used; dates valid | curl 60 with a name-mismatch message |
| 6. HTTP | Does the application answer correctly? | `curl -sS -i URL` | Expected status and body | 404 route, 405 method, 422 schema, 5xx |
| 7. Application and dependencies | Is it healthy inside? | Logs, `/health`, `/ready` | Ready, dependencies up | 503 when the model or a dependency is missing |

Two shortcuts that separate layers quickly:

- `curl -k` skips certificate verification. If a request fails normally but passes with `-k`, the network, port and application are fine, and the problem is purely the certificate.
- `curl --resolve NAME:PORT:IP` tests a name against a chosen IP without DNS. It separates layer 1 from layers 4 and 5.

### 14.3 Error signatures

| Signature | Meaning | Usual cause |
|---|---|---|
| curl 6 | Could not resolve host | DNS entry missing or wrong |
| curl 7 | Connection refused | Nothing listening, or bound to another address |
| curl 28 | Timeout | Firewall DROP, routing, frozen or overloaded process |
| curl 35 | TLS handshake failure | Protocol or cipher mismatch, or the server is not speaking TLS |
| curl 56 | Receive failure after connect | Server rejected the client certificate, or reset the connection |
| curl 60 | Certificate verification failed | See the openssl codes below |
| openssl 20 | Unable to get local issuer certificate | An issuer is missing: intermediate not sent, or root not trusted |
| openssl 21 | Unable to verify the first certificate | Same family, with only the leaf available |
| openssl 18 or 19 | Self-signed certificate (leaf, or in chain) | Private CA root not trusted by the client |
| openssl 10 | Certificate has expired | Dates |
| Name mismatch text | Name used is not in the SAN list | Wrong host, or SAN missing the name or IP |
| HTTP 502 | Gateway got a bad or no answer from the backend | Backend down, or TLS to the backend failing |
| HTTP 504 | Gateway timed out waiting | Backend slow or unreachable |

Error 20 or 21 says an issuer is missing. A name mismatch is a separate failure that can occur even with a perfect chain. Do not mix them.

### 14.4 Step 3: eliminate, then hypothesise

Build an evidence table before ranking causes.

| Evidence | What it proves works | Rules out |
|---|---|---|

For each hypothesis write what you expect to see if it is true, and one command that shows it. A hypothesis you cannot test is not ready. Change one thing at a time. Compare working against failing wherever possible (pod A against pod B, last good state against now); a difference is a lead.

### 14.5 Step 4: prove the fix from outside

1. The cause is gone: the command that diagnosed it now passes.
2. The symptom is gone: the user path works and health is green.
3. The bad case still fails: for any trust or security fix, show that an invalid input is still rejected. A fix that turns everything green by loosening a check is a regression.

Then write one preventive change: a pipeline check, a template, or a monitor.

### 14.6 Step 5: record it

Use the incident format in `docs/incidents`: symptom, timeline, evidence, root cause (one sentence), ruled out (with reasons), fix and proof, prevention. Writing the ruled-out line forces you to test assumptions.

### 14.7 Worked example: gateway backend unhealthy after HTTP to HTTPS (training scenario)

Symptom: the gateway backend pool turns unhealthy and users get 502 after the Backend HTTP Setting changes from HTTP on 8000 to HTTPS on 8443. Last known good: HTTP on 8000.

| Evidence | What it proves works | Rules out |
|---|---|---|
| `curl -k` returns 200 directly on the backend IP and port | Network, port, socket binding, application, and the pod speaks TLS | "Traffic never reaches the pod", socket binding |
| `curl --resolve` reached the certificate step before failing | Name resolution is not involved | Adding or changing a DNS entry |
| SAN contains the host name used; Host override is the same name | Name matches | Reissuing the certificate with the FQDN |
| Dates valid | Not expiry | Expired certificate |
| The root uploaded to the gateway is the same file used in the curl test | The trust anchor is the one named by the CA team | A missing or wrong root |
| `s_client` shows one certificate (depth 0), errors 20 then 21 | The failure starts at layer 4 | Not applicable: this is the lead |

Root cause: the pod sends only the leaf. The issuer is an intermediate, so a client holding only the correct root cannot build the path from leaf to root. Confirm with `openssl verify -CAfile root.crt server.crt` (error 20), then add `-untrusted intermediate.crt` (OK). Fix: the pod owner builds the leaf followed by the intermediate and mounts it as the pod's certificate file; the CA team only supplies the intermediate. Proof: `s_client` shows two certificates and return code 0, curl with the root returns 200, backend health turns healthy. Prevention: a post-deploy chain check that fails the release unless the served chain verifies against the root. Microsoft's [end-to-end TLS page](https://learn.microsoft.com/en-us/azure/application-gateway/ssl-overview) recommends backend certificates that include the root and intermediates.

### 14.8 Habits that fail

| Habit | Why it fails | Replace with |
|---|---|---|
| Starting with the most familiar cause | You fix the wrong thing | Walk the layers |
| Changing several things at once | You cannot tell what worked | One change, then re-test |
| Reading only the top-level message | The detail is one layer down | `s_client`, logs, probe detail |
| Declaring a fix without a negative test | You may have disabled a check | Prove the bad case still fails |
| Trusting "it should work" | Configuration is not evidence | Run the command |

### 14.9 Quick symptom table

Start by naming the layer. Then use the first command in the row.

| Symptom | Likely layer | First command | Then |
|---|---|---|---|
| `curl` exit 7 | TCP, nothing listening | `sudo ss -lntp \| grep :PORT` | `systemctl status`, journal |
| `curl` exit 28 | Dropped or frozen | `ps`, `systemctl status`, firewall rules | `kill -CONT`? check `iptables -S` |
| `curl` exit 6 | DNS | `getent hosts NAME` | resolver config |
| `curl` exit 60 | Trust or name | `openssl s_client -connect H:443 -servername H` | check SAN, chain, truststore |
| `curl` exit 56 on mTLS | Server rejected client cert | server log | verify client chain against server CA |
| 404 / 405 | HTTP routing | `curl -i`, `/openapi.json` | path and method |
| 422 | Contract | read `detail[].loc` | fix payload |
| 503 | Dependency down | `curl /ready`, `ls artifacts` | journal for the load error |
| 500 | Code | journal traceback | reproduce in a test |
| Service `failed` at start | Unit or app | `journalctl -u NAME -n 30` | status code table in 10.2 |
| `activating (auto-restart)` | Crash loop | journal, `NRestarts` | find the first error |
| Works manually, fails under systemd | Environment | compare `User`, cwd, env, absolute paths | `/proc/PID/environ` |
| `No module named pytest` | Wrong interpreter | `which python` | activate the venv |

## 15. Command cheat sheet

```text
# Service
systemctl status|start|stop|restart|enable|disable|cat|show NAME
systemctl daemon-reload ; systemctl reset-failed NAME
systemctl edit NAME ; systemctl revert NAME
journalctl -u NAME -n 50 --no-pager ; journalctl -u NAME -f
journalctl -u NAME --since "10 min ago" -p err ; journalctl -b -1 -u NAME
systemd-analyze verify FILE ; systemd-analyze security NAME

# Process and socket
ps aux | grep '[u]vicorn' ; sudo ss -lntp 'sport = :8000'
systemctl show -p MainPID --value NAME
sudo cat /proc/PID/environ | tr '\0' '\n'

# Network
ip addr ; ip route ; hostname -I ; getent hosts NAME
curl -v --connect-timeout 5 --max-time 15 URL ; echo $?
curl -sS -o /dev/null -w "%{http_code}\n" URL
nc -vz -w 5 HOST PORT

# TLS
openssl s_client -connect H:443 -servername H -showcerts </dev/null
openssl x509 -in X.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -CAfile ca.crt server.crt
curl --cacert ca.crt --cert client.crt --key client.key https://localhost:8443/health

# Python / tests
source .venv/bin/activate ; python -m pytest -q ; python -m pytest -v
python -m pip install -r requirements-lock.txt ; python -m pip check
python -m training.train

# Git hygiene
git status --short ; git diff --cached ; git log --oneline -5
git ls-files | grep -E '\.(key|pem)$' || echo none
```

## 16. Checklists and templates

### 16.1 Definition of done for a feature

1. Clear requirement and acceptance criteria.
2. Implementation with typed schema at the boundary.
3. Positive and negative tests.
4. Authorisation and failure behaviour considered.
5. Logs and health visible.
6. Trade-off written down.
7. Reproducible demonstration with evidence.
8. For releases: rollback and ownership.

### 16.2 Production-readiness checklist

- Runs as non-root; no secrets in files, images or Git.
- Configuration external; defaults safe.
- Liveness and readiness defined; restart policy and limits set.
- Logs structured enough to correlate; metrics and alerts defined.
- Backup or rebuild path tested; rollback tested.
- Dependency and artifact provenance known.
- Security group or firewall least-privilege; TLS where data crosses a boundary.
- Capacity and cost estimated; load test run with stated assumptions.
- Runbook and owner named.

### 16.3 Incident report template

```text
ID / title:
Impact:
Expected vs observed:
Hypothesis (initial):
Commands run:
Logs / evidence (file names):
Failed attempts:
Root cause:
Resolution:
Recovery validation (original symptom retested):
Prevention:
```

### 16.4 Decision record template

```text
ID, date:
Context:
Decision:
Alternatives considered:
Consequences:
Revisit when:
Status: proposed | accepted | superseded
```

### 16.5 Design review questions

Where does state live? What happens when each dependency fails? What is the blast radius of a bad deploy? How do we roll back? What is logged and who sees it? Who is allowed to call this, and how do we know? What is the cost per request? What would we do at 10x load?

## 17. Glossary

| Term | One line |
|---|---|
| Adapter | Function that converts an API object into the model's input |
| Artifact | Saved trained model plus metadata |
| CA | Certificate authority; signs certificates |
| Chain of trust | Leaf, intermediates, root |
| CSR | Request for a CA to sign a public key |
| Drop-in | Partial override file for a systemd unit |
| Extrapolation | Predicting outside the training range |
| Liveness / readiness | Process answering / able to do the job |
| Loopback | `127.0.0.1`; reachable only from the same host |
| mTLS | Both sides present certificates |
| PID 1 | First process; systemd |
| Pydantic | Library that validates data against typed classes |
| SAN | Names a certificate is valid for |
| SNI | Hostname sent at TLS start to select a certificate |
| Socket | IP, port and protocol owned by a process |
| Start limit | systemd cap on starts per interval |
| Truststore | Roots a party accepts |
| 422 | Request understood, content invalid |

---

# Part V. Growth

## 18. Mistakes and corrected mental models

The most valuable section. Add to it every time something surprises you.

| When | What happened | Wrong mental model | Corrected model |
|---|---|---|---|
| W3 | Rushed submission relied on prepared commands | "Running it" equals "knowing it" | Rebuild from notes, predict output, explain every command |
| W4 | `No module named pytest` | System `python3` is the project's Python | The venv must be active, or use `.venv/bin/python` explicitly |
| W4 | `.upper` without brackets passed a method as the log level | Methods and values look alike | `.upper()` calls; `.upper` is the function object |
| W4 | `mv` renamed frozen-process evidence to "manual-stop" | A conditional instruction was run unconditionally | Read the file before renaming; evidence names must match scenarios |
| W4 | Assumed `After=` makes a service start at boot | Ordering and enabling are the same | `After=` is when; `WantedBy=` and `enable` are whether |
| W4 | Assumed `kill -STOP` terminates | Any `kill` ends a process | Signals differ; SIGSTOP pauses, SIGKILL terminates |
| W4 | Assumed the server omits the root certificate | Servers never send roots | Servers may send a cross-signed root; trust comes from the truststore, not what the server sends |
| W4 | `git commit --amend` after push caused divergence | Amend is always safe | Never rewrite pushed history; make a new commit |
| W4 | Built a bundle as root, intermediate, leaf | One bundle order fits every use | A server-presented chain is leaf first; a trust bundle's order does not matter. Ask what the file is for |
| W4 | Believed the root in the system store would fix a leaf-only server | Root trust alone completes any chain | The leaf was signed by the intermediate; the server must send the intermediate (or the client must hold it) |
| W4 | Diagnosed a gateway backend failure by guessing DNS and the certificate name | The familiar cause is the likely cause | Eliminate layer by layer; `curl -k` passing and `--resolve` reaching the certificate step ruled out network, DNS and app, leaving the missing intermediate |
| W4 | Pasted URLs became markdown links | Terminal copy equals plain text | Check for `](http` in files after pasting |
| W4 | Incident block not run, files missing | "I pasted it" equals "it ran" | Verify with `ls` and `git ls-files` before claiming |

## 19. Open loops and parked topics

| Item | Status |
|---|---|
| SSH-disconnect evidence file | To do |
| Fill "Failed attempts" in incidents; "own words" answers in docs | To do |
| Write a unit from the eight questions (Redis worker) | In progress, section by section |
| Notify mentor, rehearse three demos without AI | To do |
| Confirm with mentor: `APP_HOST`, tenure rule, `/health` change, API ranges vs training ranges, bad `LOG_LEVEL` behaviour | Open questions |
| By-hand probability exercise (coefficients, scaler, sigmoid) | Parked |
| Live reproduction of HTTP 500 with process alive | Tests only so far |
| `nft` vs `iptables`, kernel packet path | Parked |
| OOM and kernel logs on small instances | Parked |
| Certificate revocation and OCSP | Parked |
| Docker, hardened and shared base images, Kubernetes probes | Design only; brief excludes this week |
| System design self-study | Own plan after the session |
| Dedicated service account, systemd sandboxing, watchdog | Candidate improvements |

## 20. Changelog

| Date | Change |
|---|---|
| 2026-12-12 | Added the standing goal and build loop to chapter 0 |
| 2026-12-12 | Rewrote chapter 14 as a troubleshooting method (symptom, layer walk, signatures, elimination table, fix proof, record) with a worked gateway example; one new mistakes row |
| 2026-12-12 | Added section 8.7 to 8.9: gateway handshake walkthrough, bundle order, cipher suites, ephemeral key shares, key derivation, EncryptedExtensions; two new mistakes rows |
| 2026-12-09 | Document created. Consolidated Weeks 1 to 4: system and layer model, Python object model, ML lifecycle, API contracts, systemd, networking, TLS and mTLS, reliability, incident method, design method, decision log, evolution path, playbooks, mistakes log |

**Next entries to add:** results of the three rehearsal demos; mentor answers to the open questions; any new decisions (append to chapter 12); the next week's task and what it adds to the evolution path.
