# Dependency inventory for the claims API image

Image inspected: `insurance-api:v1-week5` (single stage, installed from `requirements-lock.txt`).
Result: 35 installed packages, of which 24 are needed at runtime.

## Method

Four kinds of evidence, because each alone is incomplete:

1. Static: what `app/`, `training/`, `tests/` and `scripts/` import.
2. Metadata: each package's declared requirements, followed from the seven runtime roots, skipping requirements that do not apply on Linux.
3. Runtime: which third-party modules load when `app.main` is imported and the model is loaded.
4. Proof: a clean container running the tests with the dev file, a runtime image that passes the parity check, and a break test.

Checks run: `pip check` (no broken requirements). `pip inspect` marked 35 of 35 packages as requested, because the lock installs every line, so pip itself cannot
tell direct from transitive packages after a lock install.

## Runtime packages (24, 349 MB by file size)

Direct, declared in `requirements.txt` (7):

| Package | Version | MB | Why it is in the image |
|---|---|---|---|
| fastapi | 0.143.1 | 1.6 | imported by `app/` |
| uvicorn | 0.54.0 | 0.7 | launcher in `CMD`, not imported by the app |
| pydantic | 2.14.1 | 4.2 | imported by `app/` |
| joblib | 1.6.0 | 2.0 | imported by `app/`, loads the model |
| pandas | 3.0.6 | 69.3 | imported by `app/model.py` to build the request frame |
| scikit-learn | 1.9.1 | 46.6 | named by the model pickle (Pipeline, StandardScaler, LogisticRegression) |
| numpy | 2.5.4 | 68.7 | named by the model pickle (arrays) |

Transitive (17):

| Package | Version | MB | Evidence |
|---|---|---|---|
| scipy | 1.18.1 | 139.5 | imported by scikit-learn (break test traceback) |
| pydantic-core | 2.50.1 | 5.4 | in the closure, loaded at runtime |
| narwhals | 2.27.1 | 5.3 | in the closure, loaded at runtime |
| anyio | 4.15.1 | 1.4 | in the closure, loaded at runtime |
| click | 8.5.0 | 1.0 | in the closure, not loaded by the import test |
| python-dateutil | 2.9.0.post0 | 0.8 | in the closure, loaded at runtime |
| starlette | 1.8.0 | 0.7 | in the closure, loaded at runtime |
| idna | 3.20 | 0.5 | in the closure, not loaded by the import test |
| opentelemetry-api | 1.45.1 | 0.5 | required by fastapi (pipdeptree), loaded at runtime |
| typing-extensions | 4.16.0 | 0.4 | in the closure, loaded at runtime |
| h11 | 0.16.0 | 0.2 | in the closure, not loaded by the import test |
| threadpoolctl | 3.7.0 | 0.2 | imported by scikit-learn (break test traceback) |
| cloudpickle | 3.1.2 | 0.1 | required by joblib (pipdeptree), loaded at runtime |
| typing-inspection | 0.4.4 | 0.1 | in the closure, loaded at runtime |
| six | 1.17.0 | 0.1 | in the closure, loaded at runtime |
| annotated-types | 0.8.0 | 0.1 | in the closure, loaded at runtime |
| annotated-doc | 0.0.5 | 0.0 | in the closure, loaded at runtime |

Four packages (scipy, pandas, numpy, scikit-learn) are 324 MB, 93% of the runtime set, and all four are needed.

The import test is a lower bound. It did not load `uvicorn` (the launcher), `click`, `h11` or `idna`, and all four are needed.

## Test and dev packages (8, in `requirements-dev.txt`)

pytest 9.1.1, httpx 0.28.1 (the test client), and their packages: httpcore 1.0.9, certifi 2026.7.22, iniconfig 2.3.1, packaging 26.3, pluggy 1.6.0, pygments 2.21.0.
None is required by the 24 runtime packages. 55 tests pass in a clean container that installs only `requirements-dev.txt`.

## Dropped (2)

colorama 0.4.6 and tzdata 2026.5. Nothing requires them on Linux. They were probably in the lock because it was created on another operating system (not verified).
Removing them did not break the tests or the parity check.

## Base image

`pip` 26.3 (6.2 MB) belongs to the Python base image. The multi-stage build keeps it out of the virtual environment, but it remains in the base layers.

## Inference dependencies (serialized model)

The artifact is a dictionary with a `pipeline` and `metadata`. The classes it names, read by watching the unpickler:

`sklearn.pipeline.Pipeline`, `sklearn.preprocessing._data.StandardScaler`, `sklearn.linear_model._logistic.LogisticRegression`,
numpy `dtype`, `ndarray`, `_reconstruct`, `scalar`, and `joblib.numpy_pickle.NumpyArrayWrapper`.

The model names only these. Importing them pulls in scipy and threadpoolctl. `app/` imports none of scikit-learn, numpy or scipy,
yet the service cannot load the model without all three.
`artifacts/metadata.json` is written by `training/train.py` and is not read by the app. The app reads the copy embedded in the artifact.

## Break test

On the runtime image, deleting one package inside a throwaway container and loading the model:

| Removed | Result |
|---|---|
| scipy | `ModuleNotFoundError: No module named 'scipy'` (from `sklearn/utils/_param_validation.py`) |
| threadpoolctl (0.2 MB) | `ModuleNotFoundError: No module named 'threadpoolctl'` (from `sklearn/utils/parallel.py`) |
| uvicorn | `No module named uvicorn`, the service never starts |

A package that the code never imports can still be required, and size is not a guide to safety.

## Size result

| | single stage | multi-stage |
|---|---|---|
| Package layer | 398 MB | 377 MB |
| Image, disk usage | 691 MB | 665 MB |
| Image, content size | 158 MB | 152 MB |

A saving of about 3.8%. The packages that remain are the bulk of the image. A larger saving would need a design change, for example not using pandas
in `app/model.py` or a different model format, and each would need its own parity test.

## Not done

- `ldd` on the native libraries. The wheels bundle their own (`numpy.libs`, `scipy.libs`), and the base image provides the C library.
- A software bill of materials and a vulnerability scan (Tasks 9 and 10).
- The container still runs as root (Task 7).
