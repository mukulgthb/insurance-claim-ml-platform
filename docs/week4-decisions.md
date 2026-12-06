# Week 4 design decisions (to confirm with mentor)

1. Legacy POST /predict stays unchanged. The Task 4 schema, with a mandatory
   non-empty claim_id, is served at POST /v1/predict.
2. policy_tenure_days = 0 is not valid. The brief says "non-negative", but a
   policy with zero days of tenure is treated as invalid. The model contract
   already requires >= 1. This deliberately differs from the brief's
   assumption table.
3. Service configuration variables: APP_ENV, APP_HOST, APP_PORT, LOG_LEVEL.
   All are non-sensitive. APP_HOST defaults to 127.0.0.1.
