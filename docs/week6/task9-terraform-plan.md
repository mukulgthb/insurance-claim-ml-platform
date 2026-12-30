# Task 9 execution plan — Terraform and identity

The assignment wording is reproduced exactly. Everything below it maps practice
onto that wording; it does not change what was asked.

## Assignment wording

1. Create the Terraform state storage with soft delete. Write Terraform for the
   resource group, ACR Basic, a storage account with a models container,
   user-assigned identities, tags and the budget. Pin provider versions and
   commit the lock file.
2. Create the Azure Resource Manager service connection with workload identity
   federation, scoped to the resource group. Do not grant access to all
   pipelines. Add branch control and required template checks.
3. Build the infra pipeline: plan on pull requests, apply the saved plan after
   approval, destroy after approval. Run a trial destroy and recreate.
4. Push the candidate image to ACR from the app-ci publish stage and record its
   registry digest.

## Practice mapped to each bullet

| Bullet | Practice applied | Evidence produced |
|---|---|---|
| 1 | TF-01 state topology, TF-02 state bootstrap, TF-03 version constraints and lock file, TF-06 typed variables and validation, TF-07 naming and tags, TF-10 state storage protected by prevent_destroy | Decision record on state layout, committed lock file, plan output, restore rehearsal |
| 2 | TF-08 workload identity federation, scope justified per resource, branch control | Connection configuration, scope audit, rejected run from an unauthorised branch |
| 3 | TF-09 saved plan and staleness bound, TF-10 lifecycle guards versus required destroy, TF-11 baseline static analysis gate | Plan on pull request, applied plan, trial destroy log, recreate log |
| 4 | No Terraform practice; this is the publish step, and it produces the registry digest that fills the registry_digest field left null in the Task 3 manifests | ACR digest recorded, manifest field populated |

## Decision: no child modules in this configuration

The modularisation gates were run against this estate rather than assumed.

Gate 1, second use. Fails. There is one instantiation and no second environment
with a date attached. Extraction would be paid for on every future change with
nothing buying it back.

Gate 2, interface size. Not applicable until extraction is proposed. Recorded
here as the test to apply if it is: if the caller would supply most of the
underlying arguments, the module is a pass-through and should not exist.

Gate 3, boundary other than repetition. Fails. One team, one change cadence, no
external consumers of this configuration. Guardrails are delivered instead
through variable validation, which costs nothing at the boundary.

Gate 4, change latency. Favours direct resource blocks. Six resources that are
edited rarely after creation, where indirection would add files to an already
short path.

Verdict: direct resource blocks, with for_each over a map wherever a set of
similar resources repeats, which removes duplication while keeping the
resources visible. Blast radius is not a reason to extract child modules, since
modules share the root state; if blast radius becomes the concern, the answer is
a separate root module and a separate state, which is a different decision.

Reversal signal: a second environment or a second consuming team. Either flips
gate 1 or gate 3 and makes extraction justified on evidence rather than
preference.

## Deliberately out of scope this week

Workspaces, because one environment exists. Terragrunt, because there is no
environment duplication to remove. Published or registry modules, because there
are no cross-team consumers. GitOps tooling such as Atlantis, because the brief
specifies pipeline-applied runs. Each of these is a defensible choice at a
different scale, and the reason for excluding it is scale, not disagreement.

## Benchmark rows this task can evidence

State hygiene through soft delete plus a restore rehearsal. Structure through
the written gate decision above. Change safety through a plan that was reviewed
and a run that was rejected. Identity through a documented scope audit.
Operability through the trial destroy. Cost awareness through tags and the
budget. Reasoning through decision records.

Testing is only partly covered: validation and a baseline static analysis gate
are cheap to add to the pipeline and are worth doing while the pipeline is being
written, because retrofitting a gate after the fact is harder to justify.

## Evidence

Collected in docs/week6/evidence/task9-foundation.txt, with the decision records
in the Task 6 decision log.
