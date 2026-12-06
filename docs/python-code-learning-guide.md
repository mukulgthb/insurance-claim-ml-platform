# Python Code Learning Guide

This guide explains the insurance-claims project, the Python concepts it uses,
and how execution flows from training through HTTP prediction. It is intended
to grow as the project is expanded.

## Project Goal

The project demonstrates a complete local model-serving lifecycle:

```text
Synthetic data
  -> train/test split
  -> preprocessing
  -> logistic regression
  -> evaluation
  -> serialized artifact
  -> FastAPI HTTP endpoint
  -> validated prediction
```

Training and serving are separate responsibilities:

- `training/train.py` creates and evaluates the model.
- `app/model.py` loads and uses the trained model.
- `app/main.py` exposes the model through HTTP.
- `tests/test_api.py` verifies the API and model behavior.
- `artifacts/model.joblib` is the handoff between training and serving.

The model predicts whether a synthetic claim should be routed for manual
review. It is not a real insurance, fraud, or underwriting system.

---

## 1. Python Basics Used in the Project

### Variables and Constants

```python
MODEL_VERSION = "synthetic-claims-v1"
```

This creates a string variable. The uppercase name indicates that the value is
a project constant, although Python does not enforce constants.

Numbers, strings, booleans, lists, dictionaries, and sets are commonly used:

```python
claim_amount = 25000.0       # float
policy_tenure_days = 400     # int
requires_review = True        # bool
features = ["claim_amount"]  # list
metadata = {"threshold": 0.5}  # dictionary
expected = {"claim_amount"}  # set
```

### Functions

```python
def generate_data(rows=2000, seed=42):
    ...
    return features, labels
```

A function:

- gives a block of code a name
- can accept parameters
- can return values
- can be reused

`rows` and `seed` are default arguments. They are used when the caller does not
provide values:

```python
features, labels = generate_data()
features, labels = generate_data(rows=500, seed=10)
```

The return values can be assigned to variables with tuple unpacking.

### Dictionaries

```python
metadata = {
    "model_version": "synthetic-claims-v1",
    "threshold": 0.5,
}
```

Dictionaries store named values:

- `"model_version"` is a key
- `"synthetic-claims-v1"` is its value
- `metadata["threshold"]` returns `0.5`

### Lists and Sets

Lists preserve order:

```python
FEATURES = [
    "claim_amount",
    "policy_tenure_days",
    "previous_claims",
    "incident_delay_days",
]
```

Sets are unordered collections optimized for membership and difference
checks:

```python
received = set(values)
expected = set(FEATURES)
missing = expected - received
extra = received - expected
```

### `if` Statements

```python
if probability >= threshold:
    requires_manual_review = True
else:
    requires_manual_review = False
```

An `if` statement runs code only when its condition is true.

### `for` Loops

```python
for claim in claims:
    print(claim["claim_id"])
```

A `for` loop processes each item in a collection.

The project also uses list comprehension and generator expression syntax:

```python
high_claims = sum(
    1 for row in summary_rows
    if row["category"] == "high"
)
```

This counts rows whose category is `"high"`.

### Exceptions

```python
raise ValueError("claim_id must not be empty")
```

`raise` creates an error. `try/except` handles an error that has occurred:

```python
try:
    claim_amount = int(row["claim_amount"])
except ValueError as error:
    raise ValueError(
        f"Invalid numeric value: {error}"
    )
```

An `f-string` inserts a value into text:

```python
print(f"Training rows: {len(x_train)}")
```

### Classes

```python
class ModelService:
    def __init__(self, artifact_path=MODEL_PATH):
        ...

    def predict(self, values):
        ...
```

A class combines state and behavior:

- attributes describe the object
- methods perform actions
- `__init__()` initializes a new object
- `self` refers to the current object

For example:

```python
service = ModelService()
probability_result = service.predict(values)
```

`service` is an instance of `ModelService`.

### Direct-Execution Block

```python
if __name__ == "__main__":
    main()
```

This calls `main()` only when the file is executed directly.

It does not run when the file is imported as a module.

For example:

```bash
python -m training.train
```

executes `training/train.py` as a module and reaches `main()`.

---

## 2. Filesystem Paths

The project uses `pathlib.Path`:

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = ROOT / "artifacts"
MODEL_PATH = ROOT / "artifacts" / "model.joblib"
```

`__file__` identifies the current Python source file.

`resolve()` returns an absolute path.

`parents[1]` moves two levels from `training/train.py`:

```text
training/train.py
  parent 0 = training
  parent 1 = repository root
```

The `/` operator joins path components.

Useful checks and operations include:

```python
artifact_path.is_file()
MODEL_FILE.exists()
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
model_path.stat().st_size
```

---

## 3. pandas and DataFrames

`pandas` represents tabular data with `DataFrame` objects.

```python
features = pd.DataFrame(
    {
        "claim_amount": [25000, 80000],
        "policy_tenure_days": [400, 1200],
        "previous_claims": [1, 2],
        "incident_delay_days": [3, 10],
    }
)
```

Conceptually:

| claim_amount | policy_tenure_days | previous_claims | incident_delay_days |
|---:|---:|---:|---:|
| 25000 | 400 | 1 | 3 |
| 80000 | 1200 | 2 | 10 |

Selecting a column:

```python
features["claim_amount"]
```

Selecting a column subset:

```python
features[FEATURES]
```

Selecting the first rows:

```python
features.head()
```

At inference, the project creates one row in a defined column order:

```python
frame = pd.DataFrame(
    [[values[name] for name in EXPECTED_FEATURES]],
    columns=EXPECTED_FEATURES,
)
```

JSON key order has no effect because the code explicitly uses
`EXPECTED_FEATURES` to determine column order.

---

## 4. NumPy and Synthetic Data

NumPy provides arrays and random-number operations.

```python
rng = np.random.default_rng(seed)
claim_amounts = rng.uniform(1000, 100000, rows)
tenures = rng.integers(1, 3651, rows)
labels = rng.binomial(1, probability)
```

- `uniform()` produces decimal values inside a range.
- `integers()` produces whole-number values inside a range.
- `binomial(1, probability)` produces `0` or `1` for each example.
- `exp()` calculates the exponential function.

The random seed makes the generated data reproducible.

---

## 5. Training Data: Features and Labels

The project uses standard machine-learning names:

```text
X = input features
y = target labels
```

For this project:

```text
X = claim_amount
    policy_tenure_days
    previous_claims
    incident_delay_days

y = requires_manual_review
```

`y` has two classes:

- `0`: no manual review
- `1`: manual review

The target relationship is invented by the synthetic-data generator. The
learning process is real, but the resulting model does not represent real
insurance decision-making.

The feature contract is:

1. `claim_amount`
2. `policy_tenure_days`
3. `previous_claims`
4. `incident_delay_days`

It must remain consistent between training and inference.

---

## 6. Train/Test Split

```python
x_train, x_test, y_train, y_test = train_test_split(
    features,
    labels,
    test_size=0.2,
    random_state=42,
    stratify=labels,
)
```

With 2,000 rows and `test_size=0.2`:

```text
1,600 rows -> training
400 rows   -> held-out testing
```

The terms mean:

- `x_train`: features seen during learning
- `y_train`: labels seen during learning
- `x_test`: features used only for evaluation
- `y_test`: expected labels for evaluation

`random_state=42` makes the split reproducible.

`stratify=labels` attempts to preserve the class distribution in both subsets.

A model should be evaluated on data it did not use for fitting. Otherwise,
evaluation can repeat information learned during training and appear overly
optimistic.

---

## 7. StandardScaler

The pipeline first applies `StandardScaler`:

```python
StandardScaler()
```

It learns one mean and scale for every input feature:

```text
scaled value = (original value - training mean) / training scale
```

For example, if a feature has:

```text
training mean = 40,000
training scale = 25,000
```

then a value of `65,000` becomes:

```text
(65,000 - 40,000) / 25,000 = 1.0
```

The scaler's fitted values include:

- `mean_`: learned feature averages
- `var_`: learned variances
- `scale_`: factors used for standardization

These values are learned from `x_train`.

During inference, `transform()` uses those stored training values. It does not
calculate a new mean from one incoming request.

---

## 8. LogisticRegression

After scaling, logistic regression calculates a score:

```text
score = intercept
      + coefficient_1 * scaled_feature_1
      + coefficient_2 * scaled_feature_2
      + ...
```

A sigmoid transformation converts the score into a probability from `0` to `1`.

The fitted classifier exposes:

- `coef_`: learned feature coefficients
- `intercept_`: learned intercept
- `classes_`: class labels in column order

Positive coefficients increase the probability of class `1`. Negative
coefficients decrease it.

The coefficients have the strongest readable meaning after considering the
scaler and feature units. Large numeric values do not automatically mean
large importance because the features are scaled before fitting.

---

## 9. Pipeline

```python
pipeline = Pipeline(
    [
        ("scaler", StandardScaler()),
        (
            "classifier",
            LogisticRegression(
                max_iter=1000,
                random_state=42,
            ),
        ),
    ]
)
```

The Pipeline connects ordered processing stages:

```text
Data
  -> scaler.fit_transform(training data)
  -> classifier.fit(scaled training data)
```

During prediction:

```text
New data
  -> scaler.transform(new data)
  -> classifier.predict_proba(scaled new data)
```

The Pipeline is saved as one object. This ensures that serving uses exactly
the preprocessing and classifier fitted during training.

Named steps can be inspected:

```python
pipeline.named_steps["scaler"]
pipeline.named_steps["classifier"]
```

---

## 10. `fit()`, `predict()`, and `predict_proba()`

### `fit()`

```python
pipeline.fit(x_train, y_train)
```

`fit()` learns parameters:

- scaler means and scales
- logistic-regression coefficients
- logistic-regression intercept

It is a training operation. A normal prediction request should not call it.

### `predict()`

```python
predictions = pipeline.predict(x_test)
```

`predict()` applies the fitted Pipeline and returns classes, such as `0` or `1`.

### `predict_proba()`

```python
probabilities = pipeline.predict_proba(x_test)
```

`predict_proba()` returns one probability column for each class.

The project finds the column associated with class `1`:

```python
positive_index = list(pipeline.classes_).index(1)
probability = probabilities[:, positive_index]
```

This avoids assuming that class `1` is always in the second column.

---

## 11. Evaluation

### Accuracy

```python
accuracy_score(y_test, predictions)
```

Accuracy is:

```text
number of correct predictions / number of test examples
```

It can be misleading when classes are imbalanced.

### ROC AUC

```python
roc_auc_score(y_test, positive_probabilities)
```

ROC AUC measures how consistently the model ranks positive examples above
negative examples at different probability thresholds.

It is not the same as accuracy and is not directly a percentage of correct
decisions.

The project reports:

- accuracy
- ROC AUC
- training-row count
- test-row count

These metrics describe synthetic held-out data. They do not establish model
quality for real claims.

---

## 12. Serialization and the Artifact

```python
artifact = {
    "pipeline": pipeline,
    "metadata": metadata,
}

joblib.dump(artifact, model_path)
```

`joblib.dump()` serializes Python objects into a file.

Serialization means converting live Python objects into bytes that can be
stored or transmitted.

Later:

```python
artifact = joblib.load(artifact_path)
```

reconstructs the objects in memory.

The artifact contains:

```text
pipeline
  -> fitted StandardScaler
  -> fitted LogisticRegression

metadata
  -> feature names
  -> model version
  -> positive class
  -> decision threshold
  -> training timestamp
  -> environment versions
  -> evaluation metrics
```

It does not contain the complete training script or the original training
dataset. It can also not serve HTTP requests by itself.

Only load artifacts created by trusted local code. A joblib file can contain
serialized Python objects and should not be loaded from an untrusted source.

---

## 13. Model Loading

The `ModelService` class in `app/model.py` is responsible for loading and using
the artifact.

```python
artifact = joblib.load(artifact_path)
pipeline = artifact["pipeline"]
metadata = artifact["metadata"]
```

The initialization code verifies:

1. the artifact file exists
2. metadata features match the API's expected features
3. fitted Pipeline features match the expected names
4. the positive class exists in `pipeline.classes_`
5. the threshold can be converted to a float

These checks catch incompatible model artifacts early.

The app loads the artifact during startup, not for each request:

```text
Startup -> load and verify artifact -> reuse for requests
```

This improves consistency and avoids repeated disk reads.

---

## 14. Feature Compatibility

Feature compatibility has two separate contracts:

### HTTP API Contract

Pydantic validates incoming JSON:

- field names
- data types
- required fields
- allowed ranges
- extra fields

### Model Contract

The trained model requires:

- exactly the fitted feature names
- values in the expected feature order
- preprocessing compatible with training

The API contract and model contract are related but distinct.

An API field that is accepted for business purposes can be excluded from model
features. For example, a future optional `claim_id` should identify a claim but
must not be sent to the classifier unless the classifier was trained on it.

---

## 15. Pydantic and Request Validation

The request model is:

```python
class ClaimRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    claim_amount: float = Field(
        gt=0,
        le=1_000_000,
        allow_inf_nan=False,
    )
    policy_tenure_days: int = Field(ge=1, le=36500)
    previous_claims: int = Field(ge=0, le=50)
    incident_delay_days: int = Field(ge=0, le=365)
```

Pydantic means:

- `claim_amount` must be a float greater than `0`
- `policy_tenure_days` must be an integer from `1` through `36500`
- `previous_claims` must be an integer from `0` through `50`
- `incident_delay_days` must be an integer from `0` through `365`
- unknown fields are forbidden
- numeric strings are not silently accepted

An invalid HTTP request produces status `422`.

A missing field produces a validation error containing:

```text
type: missing
location: body, field_name
message: Field required
```

---

## 16. FastAPI Lifespan

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model_service = ModelService()

    yield

    del app.state.model_service
```

The startup path runs before `yield`.

The shutdown path runs after `yield`.

This code creates one `ModelService` and stores it in `app.state`.

If model loading fails during startup, the application should fail startup
instead of accepting requests that cannot perform inference.

---

## 17. API Endpoints

### Health

```python
@app.get("/health")
def health(request: Request):
```

This handles:

```text
GET /health
```

It reports whether the service is running and which model version is loaded.

### Prediction

```python
@app.post("/predict", response_model=PredictionResponse)
def predict(payload: ClaimRequest, request: Request):
```

This handles:

```text
POST /predict
```

FastAPI:

1. reads JSON
2. validates it as `ClaimRequest`
3. passes it to `predict()`
4. validates/serializes the returned response
5. returns JSON

`payload.model_dump()` converts the Pydantic object into a dictionary.

---

## 18. Complete Inference Flow

For this request:

```json
{
  "claim_amount": 25000,
  "policy_tenure_days": 400,
  "previous_claims": 1,
  "incident_delay_days": 3
}
```

the complete flow is:

```text
HTTP server receives POST /predict
  -> FastAPI identifies the /predict route
  -> Pydantic validates and creates ClaimRequest
  -> model_dump() creates a Python dictionary
  -> ModelService verifies the four expected feature keys
  -> values are inserted in the expected feature order
  -> pandas creates a one-row DataFrame
  -> the fitted StandardScaler transforms the row
  -> the fitted LogisticRegression calculates a probability
  -> the threshold determines the manual-review decision
  -> PredictionResponse validates the result
  -> FastAPI returns HTTP JSON
```

The response shape is:

```json
{
  "model_version": "synthetic-claims-v1",
  "requires_manual_review": false,
  "review_probability": 0.2249527593193222
}
```

`review_probability` is from `0` to `1`.

`requires_manual_review` is `true` when:

```text
probability >= threshold
```

---

## 19. API Validation

Validation protects both the application and model.

Pydantic rejects:

- missing fields
- extra fields
- numeric strings in strict mode
- negative claim amounts
- out-of-range integers
- non-finite values

The API contract and model contract both reject malformed input. Pydantic
handles HTTP payload validation first, while `ModelService.predict()` provides
an additional check for model feature selection.

Validation failures generally originate at the HTTP/request boundary. Serving
failures can originate in:

- missing or incompatible artifact
- incorrect feature names
- incorrect feature order
- mismatch between serving code and training code
- incompatible dependency versions
- application startup state

---

## 20. Middleware

```python
@app.middleware("http")
async def record_latency(request: Request, call_next):
    started = perf_counter()
    response = await call_next(request)
    duration_ms = (perf_counter() - started) * 1000
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.3f}"
    return response
```

Middleware runs around each HTTP request.

`perf_counter()` provides a high-resolution elapsed-time measurement.

The header reports server-side processing time. It does not include all client
network round-trip delay.

---

## 21. Testing Concepts

The test file uses `pytest` and `fastapi.testclient.TestClient`.

### Fixtures

```python
@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
```

The fixture creates a test client and enters the application lifespan. This
causes startup model loading to occur before the test.

### Assertions

```python
assert response.status_code == 200
```

An assertion is a testable requirement.

### Parameterization

```python
@pytest.mark.parametrize("changes", [...])
def test_invalid_input(client, changes):
```

This runs the same test several times with different input changes.

The tests cover:

- health status
- valid prediction
- direct-inference/API agreement
- invalid inputs
- missing fields
- extra fields
- key-order independence
- model reuse
- latency headers

---

## 22. Artifact Versioning

The current project uses:

```python
MODEL_VERSION = "synthetic-claims-v1"
```

It is a descriptive label. Retraining currently overwrites
`artifacts/model.joblib`.

A stronger versioned workflow should record:

- immutable artifact filename or registry identifier
- training source-code revision
- dataset identity and hash
- training random seed
- package and Python versions
- feature schema
- evaluation metrics
- creation time
- code review or approval status

A reproducible artifact handoff can include:

```text
model artifact
  -> unique model ID
  -> training code commit
  -> dataset hash
  -> dependencies
  -> schema
  -> metrics
  -> threshold
  -> creation timestamp
```

This is a future project expansion.

---

## 23. Independent Workflow for a New Dataset

When adapting this project:

1. Define the business prediction target.
2. Define the feature list and target label.
3. Inspect data types, missing values, and ranges.
4. Split data into training and test sets.
5. Build preprocessing for the actual data types.
6. Choose a baseline model.
7. Add the preprocessing and classifier to a Pipeline.
8. Fit only on training data.
9. Evaluate on held-out data.
10. Save the fitted Pipeline and metadata.
11. Verify the artifact by loading and inspecting it.
12. Define Pydantic request and response schemas.
13. Load the artifact during application startup.
14. Convert validated JSON into an ordered DataFrame.
15. Return a validated response.
16. Test valid and invalid requests.
17. Compare direct and HTTP predictions.
18. Document limitations and versioning.

---

## 24. Debugging Strategy

When a failure occurs, identify the stage:

### Startup Failure

Check:

- artifact path
- artifact existence
- `joblib.load()` compatibility
- metadata feature order
- fitted Pipeline feature names
- dependency versions

### HTTP 422

The request failed Pydantic validation.

Check:

- missing fields
- extra fields
- field types
- allowed ranges
- numeric strings
- finite numeric values

### HTTP 500

Check the application or model-serving stage:

- missing `app.state.model_service`
- feature mismatch
- incorrect DataFrame column order
- missing model classes
- invalid threshold
- pipeline loading or prediction exception

### Unexpected Probability or Decision

Check:

- `pipeline.classes_`
- positive-class column selection
- threshold
- feature order
- scaler training values
- classifier coefficients
- whether the artifact is the expected version

### Metrics Look Too Good

Check:

- whether test data was used during fitting
- duplicate or leaked data
- synthetic or time-inappropriate split
- metric choice
- class imbalance

---

## 25. Current Project Limitations

- Uses synthetic data only.
- Is unauthenticated.
- Should remain bound to localhost.
- Uses a manually assigned model label.
- Retraining overwrites the local artifact.
- Has no immutable model registry.
- Has no production monitoring or deployment platform.
- Does not establish real-world insurance suitability.
- Reported latency is server-side processing time, not network round-trip time.

These limitations should remain explicit in future documentation.
