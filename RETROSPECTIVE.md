# Retrospective: process_tracing, archived 2026-08-20

Written by the session that spent its final evening inside the terminal-review
pass, at Brian's request, on the day he decided to retire the repo and start
over. My closest, evidenced view is of tonight's work; the patterns below are
what tonight's work exposed, not a full audit of every month behind it. Where
I'm generalizing beyond what I watched happen, I say so.

## Bottom line

The repo didn't die from one bug. It died from a design that made every fix
generate a new, deeper problem at roughly the same rate the last one got
fixed, in a system that had become too methodologically elaborate to verify
cheaply. Tonight alone: a crash fix revealed a payload problem; the payload
trim revealed a bigger uncited artifact; trimming that revealed the real
question ("why does the reviewer need this bundle at all"); answering that
revealed the actual fix already half-exists in a dependency and was never
wired up. That's not bad luck — it's what happens when a system's complexity
outpaces the team's (and the tooling's) ability to see all of it at once.

## What actually went wrong

**1. The core pipeline out-grew what a small input justified.** A ~5,800-token
Wikipedia-length source document drove a single review pass to 37.7 million
prompt tokens across 581 calls — a ~6,400x amplification, measured, not
estimated. That number is a symptom of the deeper issue: verification depth
(atomic claim decomposition, per-claim provenance, graduated severity,
discriminator audits, Bayesian updating, mechanism-trace review) grew far
past what the actual size of the evidence base could economically support.
Methodological rigor and operating cost were never balanced against each
other as a single design constraint; rigor kept winning by default.

**2. "Make it cheaper" kept substituting for "make it smaller."** The first
real fix to the cost problem was a caching/prefix-reorder change. It worked —
and that was the trap. It made the redundant work *cheap* rather than
*eliminating* it, which removed the visible pressure to ever fix the
redundancy itself. The same near-miss happened at least twice more tonight
before the real design questions got asked instead of the price questions.
Brian's own pushback broke this cycle each time it recurred ("solving by
caching is missing the point"); the tooling and the working pattern did not
catch it on their own.

**3. The same bug shape recurred by construction, not by accident.** Two
distinct, independently-discovered defects tonight had the identical root
cause: a judge model was asked to emit two things in one response that had to
agree with each other, when one of them was fully computable from the other.
A `status` field the model asserted could contradict its own per-claim
severities, crashing the schema's own validator. A `unattributed_computed_claim`
severity tier asked the model whether a claim lacked attribution, in the same
response where the model was required to supply that attribution — making the
tier definitionally unsatisfiable and the reason 8 of 11 claims flipped tier
between identical runs. Two different engineers found this pattern
independently in the same evening, in two different schemas. That is a
process gap, not a one-off: nothing in how schemas got reviewed checked for
"does this field ask the model to reconcile something the code could derive."

**4. Schema/prompt changes were merged without being exercised together.**
The handoff document for the graduated-severity migration said, in its own
words: "all four [changes] merged and verified at the seams; never exercised
together." That is an honest and useful thing to write down, and it is also
exactly how the status/severity crash reached production undetected — each
piece passed its own tests, and the combination was never run against real
data until someone tried to use it. Unit-level verification was strong;
integration verification of cross-cutting schema changes was not.

**5. The coordination overhead needed to safely touch this code had become
enormous relative to the size of the fixes.** Tonight, six-plus concurrent
sessions were all working in or adjacent to one subsystem
(`central_claim_review`) at the same time, and staying safe required active
claim-checking, worktree isolation, and a running stream of
correction-of-correction messages between sessions (a "bloat source" one
session flagged turned out to already be fixed; a claimed-active lane turned
out to be a stale bookkeeping artifact; a proposed trim was corrected by
someone who'd measured the same artifact more precisely). None of this was
wasted — the corrections were real and valuable — but the fact that it took
this much cross-agent traffic to land two small, well-scoped fixes without
collision is itself a signal about how tightly coupled and how poorly
observable the codebase's internals had become.

**6. Verification of "is this fixed" kept defaulting to whether a run
completed, not whether it was cheap, small, or correct in a way a human would
recognize.** The original ~10-round repair-thrashing problem earlier in this
project's life was itself a symptom: a terminal review kept getting patched
until it produced a *passing status*, without the underlying reasons for
disagreement (binary severity, broken carry-forward after a bounded patch)
being treated as the actual defect until much later. "It ran and returned
accepted" and "this is actually right, and reasonably priced" were treated as
close enough to the same thing for longer than they should have been.

**7. Good primitives existed and weren't applied consistently.**
`SynthesisResult.rank_stability` already carried a pipeline-computed value
verbatim into the model's output, with an explicit instruction not to
re-derive it — the exact pattern that would have prevented the
artifact-search cost problem if it had been applied to every computed claim,
not just that one field. `llm_client.claim_verification.verify_report()` is
a fully deterministic, already-tested citation verifier — the discovery half
(what supports a claim) and the verification half (does that support
actually resolve) were already correctly separated in the shared library, and
the missing piece was only a path for generation-time provenance to reach the
verifier without a judge rediscovering it first. Both of these were found
*tonight*, by pushing past "how do we make this cheaper" to "why does this
need to exist at all" — a question that could have been asked much earlier
and generalized across the codebase once answered, rather than solved once
and left unpropagated.

## What to carry into whatever comes next

- **Decide what a judge needs to see, before deciding what a call can carry.**
  If a claim's truth is a deterministic function of something the pipeline
  already computed, attach the computed value and verify it in code. Reserve
  the model for claims that need genuine historical/textual judgment.
- **Never ask a judge to emit a field that agrees with another field it also
  emits, when the agreement is code-computable.** Both crash-class bugs found
  tonight were this shape. Treat it as a review-time question for every new
  judge schema: "does this field ask the model to reconcile something we
  could derive?"
- **Track cost per unit of real input, not cost per call.** A caching win
  that doesn't reduce tokens/(size of source document) is masking the number
  that actually matters. Reject "it's cheaper now" as a closed issue until
  the ratio itself has moved.
- **Require a same-day, end-to-end exercise of any schema change that touches
  a judge's response contract**, not just unit tests of the parts. "Verified
  at the seams, never exercised together" is the exact gap that let a crash
  reach production.
- **Reuse `llm_client.claim_verification` deliberately and completely** in
  whatever comes next — the graduated severity scale, the multi-support
  provenance, the deterministic `verify_report()`, and the fail-closed judge
  registration all survive the archive and are already correct. The specific
  gap to close on day one: wire generation-time provenance into
  `verify_report()` directly, without a judge rediscovering it. See
  `~/projects/data/handoffs/2026-08-20-process-tracing-rebuild-carryforward.md`
  for the full measured cost structure and reference data, and
  `project-meta/learnings.md` (commits `4fd4f7ad`, `cd02307b`) for the
  detailed provenance-fix measurements.
- **Match verification depth to input size as an explicit design constraint**,
  not an emergent property of adding one more analytical pass at a time. If
  the target inputs are Wikipedia-article-scale, the pipeline's cost and
  latency envelope should be sized against that from the start, not
  discovered as "absurd" after the fact.

## What wasn't the problem

The Van Evera methodology itself, and the ambition to make each analytical
step (diagnostic testing, Bayesian updating, discriminator audits, mechanism
tracing) rigorous and inspectable, was not the failure. The graduated
severity idea was right, and mostly landed correctly by the time the archive
decision was made. The people working the problem tonight — across six-plus
sessions — found real root causes fast and corrected each other accurately.
The failure was architectural and procedural: too much verification depth for
the input scale, too little discipline about deriving instead of asking, and
not enough end-to-end exercise of cross-cutting changes before they compounded.
