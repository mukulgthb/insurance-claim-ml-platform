# Release compatibility matrix

The manifest versions four things: the application image, the chart, the
external configuration and the model artifact. The brief asks about three
change types; the model is included as a fourth row because a matrix that
covered three of four versioned parts would leave the most consequential one
undocumented.

| Change made | Must be rebuilt | Must be revalidated | Untouched |
|---|---|---|---|
| Application only | Image | Full container regression under the same chart and configuration, plus v1 and v2 contract tests | Chart, configuration, model |
| External configuration only | Nothing | Process start, readiness, and at least one prediction | Image, chart, model |
| Chart only | Nothing; the chart is re-released at a new version | The rendered deployment first, then a functional smoke through it | Image, configuration, model |
| Model artifact only | Nothing if the artifact is external; the image if it is baked in, as it is today | Prediction output against known inputs, with tolerances re-derived | Application code, chart, configuration |

## Why each row is not optional

Application only. The image is new bytes, so nothing about it has been
observed before. The model inside it is unchanged and has a known checksum,
which is precisely why a prediction difference here points at the application
rather than at the model. This is the row exercised by rel-lab-001 against
rel-lab-002.

External configuration only. Nothing is built, which makes it tempting to skip
validation entirely. Configuration is read by the process at startup, so a bad
revision can stop the process before any test could run against it. This row is
demonstrated by failure rather than by argument, below.

Chart only. Nothing in the image changes, but the chart decides how the
container is run: probes, ports, resource limits and security context. A
perfectly good image can fail under a bad chart. The chart here has no artifact
behind it yet, so this row is reasoned design; the operations execute on AKS in
Task 10.

Model artifact only. A model change alters predictions by design, so a
regression suite that passes only proves the artifact loads. Whether the new
outputs are acceptable is a separate judgement that needs re-derived
tolerances, not reused ones.

## The rule underneath the table

What was validated last time was a combination, not a component. Changing any
one part invalidates the combination even when the other three are byte
identical, so revalidation always covers the whole combination. Rebuild and
revalidate are independent axes: the only row with no rebuild at all is also a
row that can fail completely.
