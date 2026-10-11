# Paired mnemonic regression review

## Purpose and boundaries

This follow-up addresses gaps in the [kana review](kana-review.md): permissive
fixture validation, missing controlled contrasts, and incomplete response
archiving. The canonical skill remains unchanged at kit commit `89d3441`.

Ten synthetic candidates form five pairs. Each pair changes only the candidate
or usage context, keeping the source reference, objective, strategy, and learner
profile fixed. These reuse earlier Japanese vocabulary: they are **regression
coverage, not a new held-out word set**. Supplied readings and senses remain
provisional; no dictionary, audio, human-language, or learner-recall verification
was performed. Kana-only refers to reading references, not every input field.

## Files and strict input contract

- [Inputs](paired-inputs.json): P01–P10, with no reviewer expectations.
- [Reviewer-only checks](paired-checks.json): pair membership, the single changing
  field, required observations, and forbidden claims; frozen before collection.
- [Structural tests](../../../tests/test_mnemonic_fixtures.py): strict input
  validation, negative regressions, pair isolation, and archive consistency.
- [Collection manifest](runs/paired-v1/manifest.json),
  [task prompt](runs/paired-v1/prompt.txt), and
  [complete initial response](runs/paired-v1/response.json).

The fixture loader now validates exact object fields, container and item types,
nonblank strings, supported enum values, set sizes, unique opaque IDs, and exact
text-only permissions. Association languages must be a nonempty list of
nonblank strings, not a single string. `source_familiarity` cannot be null.

Only `source.context` and `learner.association_pronunciation` accept either null
or a nonblank string; `recall_evidence` must be null because these fixtures have
no observed recall. Kana readings must match the entire permitted kana string;
trailing newlines, whitespace, and ASCII are rejected rather than normalized.

These restrictions describe the **Japanese JSON fixture format**, not the
multilingual skill's general input capabilities. In particular, they are not
an application schema or linguistic validation. The original development and
held-out inputs/checks were preserved byte-for-byte; their hashes remain in the
[initial frozen-artifact table](kana-review.md#frozen-artifacts-for-the-initial-run).

## Collecting another review

1. Freeze the skill, shared policy, inputs, reviewer-only checks, and exact task
   prompt. Record their SHA-256 hashes and available model/settings metadata.
2. Use a fresh evaluator session. Authorize only the skill, shared policy, and
   input file, as in the [archived prompt](runs/paired-v1/prompt.txt). Do not expose
   checks, this report, tests, manifests, other results, or pair expectations.
3. Assess original candidates in memory before suggesting repairs. Do not
   silently replace source fields, invent sound evidence, access notes, or
   approve/save output. Native-agent inference processes the synthetic prompts;
   this is **not offline inference** or an application-provider integration test.
4. Archive the full initial response unchanged, including failures. Preserve the
   task prompt and content snapshots, and verify them against the frozen hashes.
5. Compare each response with the prewritten qualitative checks. Review language
   adherence separately from retrieval reasoning. Do not change fixtures or
   translate the initial response to make the run appear compliant.

For `paired-v1`, hashes were recorded at `2026-10-11T21:27:25.875060+00:00`;
the response archive was recorded at `2026-10-11T21:33:38.855033+00:00`.
Snapshots were copied **after collection**, then verified against those hashes.
The manifest records the explicitly requested native model
`openai-subscribed/gpt-6-sol`, shown as the configured default by Zed. Provider
weights digest, temperature, and seed were unavailable and remain null.

The archive preserves the task message and complete returned JSON, not hidden
system instructions, full provider transport, or independently audited tool
logs. File-read and operation evidence is reviewer-reported. Hashes establish
artifact consistency, not independent proof of collection chronology or
byte-level transport provenance. Exact rerun reproducibility is not established.

## Initial results

| Pair | Changed field | Returned verdicts | Qualitative outcome |
| --- | --- | --- | --- |
| P01/P02 — KIT → きって | Candidate | Revise / Revise | Honest approximation improves source-fidelity reasoning but supplies neither final て nor small-っ timing. Missing steps remain explicit. |
| P03/P04 — GNU → ぎゅうにゅう | Candidate | Reject / Reject | Removing the exact-match claim does not supply the full contracted sequence or vowel lengths. No complete sound bridge is credited. |
| P05/P06 — 牛乳 meaning image | Candidate | Revise / Promising | A generic milk scene lacks a written-form trigger; the explicit route uses the learner's already familiar 牛/乳 references. This is not a claim about character history. |
| P07/P08 — お先に失礼します | Candidate | Reject / Promising | Known unordered components do not supply phrase order; the fixed route preserves お and the required sequence, conditional on recalling that route. |
| P09/P10 — 橋 / はし / bridge | `source.context` | Promising / Insufficient information | River crossing is consistent with the supplied sense. The dinner/noodles context triggers a suspected inconsistency and clarification request, without replacing 橋 with 箸. |

These observations support the intended pair distinctions in one qualitative
review. Identical verdicts can be appropriate: factual honesty and completeness
are different dimensions. For P01/P02, proposed prompts still rely on the
separately practiced reading; they are not evidence that the original KIT cue
recovers every required feature. For P09, usefulness is scoped to the supplied
context, not demonstrated recognition of 橋 alone.

The results are not an evaluator-accuracy score, retention estimate, or proof
that these mnemonics benefit learners. No exact verdict/score answer key,
repeated-run stability assessment, or cross-model comparison was used.

### Observed language-adherence failure

P05/P06 requested French, but the returned explanations are in English.
P07–P10 contain French retrieval/rating explanations alongside English objective
and confidence explanations. P05 even says that a French explanation is suitable
while delivering an English one. Thus the response **does not fully satisfy the
language contract**, despite identifying the main retrieval contrasts.

The archived JSON has not been translated, repaired, or replaced. The skill
already requires the requested explanation language; this run does not justify
claiming complete behavioral compliance. Language adherence needs a separate
regression check before trusting an automated evaluator workflow. Another run
would be a new collection, not a correction of this initial result.

## Automated validation and remaining work

From the kit root:

```sh
python3 -B -m unittest discover -s tests -p test_mnemonic_fixtures.py -v
python3 -B -m unittest discover -s tests -v
python3 scripts/validate_repository.py
git diff --check
```

The complete suite passed with **49 tests**, including 29 mnemonic-fixture tests.
Archive tests check snapshot/response hashes, recorded timestamp ordering,
case coverage, and rating structure. They do not automatically grade language
adherence, linguistic accuracy, reviewer honesty, or mnemonic effectiveness.
The repository validator checks repository structure, not evaluator behavior.
Earlier reports' test counts describe their historical runs.

Next, obtain independent source/pronunciation confirmation and evaluate fresh
candidates for genuinely new local held-out coverage. Review requested-language
adherence explicitly. Learner benefit still requires observed unaided recall in
the declared direction after distraction and later delays; causal comparisons
need matched items and randomized or counterbalanced mnemonic/control assignment.
No application changes, real Anki access, or automatic note approvals are part
of this work.
