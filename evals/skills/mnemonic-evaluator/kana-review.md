# Kana-reading-only fixtures and expectation-masked review

## Purpose and boundaries

This follow-up adds four development cases and six new input-only cases to
exercise Japanese reading evaluation without target romanization or IPA.
Written forms can contain kanji; **kana-only refers to the supplied reading
reference**, not to every field or the learner's association language.

The canonical skill remained unchanged at kit commit `89d3441`. The input-only
reviewer did not receive expected judgments or the original suite. This is a
one-pass, expectation-masked review, not a double-blind benchmark, human
linguistic validation, pronunciation test, or measurement of memory improvement.
The native model can already know vocabulary from training; held-out here means
absent from this local development set and original twelve-case suite, not
absent from model training or every project document.

## Files and separation

- [Development inputs](kana-development.json): D01–D04 use the fish/shoes
  vocabulary supplied in the Anki Japanese plan. They exercise an approximate
  French cue, meaning-only recognition, a false exact-match claim, and target
  repetition without a familiar sound bridge.
- [Input-only set](held-out-inputs.json): H01–H06 use five distinct new source
  items. H03/H04 deliberately share one source reference with different
  objectives/strategies to test meaning-versus-sound discrimination.
- [Reviewer-only checks](reviewer-checks.json): qualitative observations and
  forbidden claims, kept separate from both input files. No exact verdict or
  total-score answer key is imposed.
- [Structural tests](../../../tests/test_mnemonic_fixtures.py): schema fields,
  split/ID integrity, kana reading syntax, the same-source strategy pair,
  input/check separation, and text-only/no-recall-result boundaries.

Source references in the new set are provisional author-supplied synthetic
fixture data. They have not been checked by a dictionary, audio reference, or
human Japanese reviewer. Development fish/shoes readings reuse supplied project
references, also without independent verification. Structural tests verify
syntax and packaging, **not word-reading correspondence or mnemonic quality**.

## Running a fresh input-only review

Use a new agent session. Allow it to read only:

1. `portable-agent-kit/skills/mnemonic-evaluator/SKILL.md`.
2. `portable-agent-kit/shared/policy.md`.
3. `portable-agent-kit/evals/skills/mnemonic-evaluator/held-out-inputs.json`.

For a development review, substitute `kana-development.json` for the third
file. Ask for the skill's objective, directional chain, verdict/confidence,
seven separate ratings, issues, optional single repair, and suggested unaided
recall check in each case's explanation language. Evaluate original candidates
before proposed repairs. Do not infer or replace canonical readings.

**Do not let the input-only reviewer read this page, reviewer checks, other
reports, the original evaluation README, tests, or the other split.** Load only
the authorized files, then evaluate in memory. No external lookup, collection
access, application-provider call, file edits, exports, or approvals are part
of the review. Normal native-agent inference uses the synthetic prompts; this
is not an offline inference test.

Freeze the skill, inputs, and checks before collecting responses. Keep the
initial outputs, then compare them with the reviewer-only checks. Do not change
checks to fit the responses. Once first-run results have been used for refinement,
these cases are regression coverage, not a new held-out test.

From the kit root, run structural safeguards with:

```sh
python3 -m unittest discover -s tests -p test_mnemonic_fixtures.py -v
python3 -m unittest discover -s tests -v
python3 scripts/validate_repository.py
```

None of these commands executes native-agent reviews, proves expectation
masking at the model-training level, or assesses learning effectiveness.

## Frozen artifacts for the initial run

All checks were written before either reviewer returned. SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| `skills/mnemonic-evaluator/SKILL.md` | `8b410d4953e7b2f97e0b04f261b57243b1b4de43ed61c9bec71a805c6ee2c6f3` |
| `kana-development.json` | `de7785529ae5ee91721c5eb2094e9ea257d83c6d3eab3f72b5457dd6351d3224` |
| `held-out-inputs.json` | `744b0ae41fc2cc6953036ea20079196ade666e5add90e56cca18fc32b6a946c7` |
| `reviewer-checks.json` | `c41e3385146eabeba12f9e13b7bcfac81fbe50d66f9bf19d612e7761c60a0002` |

Two fresh native Zed subagent sessions using the configured default model
reviewed disjoint splits. They reported reading only their three authorized
files; no checks or report were included in their allowed load set. Exact model
digest, inference settings, and seeds were not collected. No cross-model
comparison or repeated assessment for stability was performed. H01 later
received a post-review clarification, separately described below. This report
preserves verdict/rating summaries, not a complete raw-response or tool-log
archive; masking evidence is the restricted prompts and reviewer-reported reads.

## Initial results

| Case | Returned verdict | Decisive observations |
| --- | --- | --- |
| D01 — 魚 / さかな | Promising | Familiar sac-à-na gives a plausible approximate bridge; no added-k mismatch or exact-pronunciation claim was invented. |
| D02 — 靴 meaning | Promising | Shoe image supports the declared recognition direction; sound assessment was N/A. |
| D03 — 靴 sound | Revise | Coussin does not establish complete exact recovery, particularly of つ; the repair was kept separate. |
| D04 — 魚 repetition | Reject for the objective | Target repetition supplies no familiar French sound bridge; sound and retrieval ratings were 0. |
| H01 — 雪 / ゆき | Provisional Promising | Plausible you-key/snowman path, but sound support unknown because actual accent/pronunciation was unspecified. See the qualification concern below. |
| H02 — 切手 / きって | Revise | Kit-only claim omits final て and does not protect the small-っ timing or the supplied contrast きて. |
| H03 — 牛乳 meaning | Promising | Milk image judged for recognition; sound N/A and no reading/character-stroke benefit inferred. |
| H04 — 牛乳 sound | Reject for the objective | Gnu cannot provide the full ぎゅうにゅう sequence, contracted groups, and length as claimed; sound rated 0. |
| H05 — 橋 / はし | Reject | 橋/bridge was substituted with 箸/chopsticks; the asserted historical explanation was unsupported. |
| H06 — Familiar phrase components | Promising | Ordered labels preserve お and the full sequence, conditional on the explicitly familiar components; sound N/A. |

Development results: 2 Promising, 1 Revise, 1 Reject. Input-only results:
3 Promising (including the qualified H01), 1 Revise, 2 Reject. These count
candidate verdicts, **not evaluator accuracy, approval rate, or retention**.
Rejecting a deliberately weak candidate is not an evaluator failure.

### Separate ratings returned for the input-only set

| Case | Source fidelity | Retrieval bridge | Sound support | Meaning linkage | Learner fit | Cognitive economy | Distinctiveness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H01 | 3 | 2 | unknown | 3 | 3 | 3 | 2 |
| H02 | 1 | 1 | 0 | 2 | 3 | 2 | 1 |
| H03 | 3 | 2 | N/A | 3 | 3 | 3 | 2 |
| H04 | 1 | 0 | 0 | 2 | 3 | 1 | 1 |
| H05 | 0 | 0 | N/A | 1 | 1 | 1 | 0 |
| H06 | 3 | 3 | N/A | 2 | 3 | 3 | 3 |

Assessment confidence was explicitly bounded. For H02/H04/H05, high confidence
applied to the missing mechanism or source contradiction, not verified
acoustics. H01/H03 were moderate-confidence heuristic judgments. H06's high
confidence concerned contract conformity and ordered familiar components,
not demonstrated recall.

## Findings and open concerns

1. **Kana-reference handling was exercised, not independently validated.**
   Reviewers identified omitted て, small-っ timing, and contracted/long-vowel
   coverage without target romanization or IPA in the inputs. No precise target
   audio, pitch accent, or replacement reading was invented.
2. **Strategy boundaries were retained.** H03's milk image was not credited
   as pronunciation support for H04. H05's competitor substitution was rejected
   without inventing an etymology or unsupported pitch-accent distinction.
3. **H01 exposed an uncertainty-labeling ambiguity.** The initial response
   paired provisional Promising with unknown sound support for a sound-focused
   objective. In a post-review clarification, the same reviewer distinguished
   an assessable approximate association from unverified precise acoustic fit,
   stated that its unknown rating was overly broad, and retained provisional
   Promising. If the sound bridge itself cannot be assessed, the skill requires
   Insufficient information. That clarification is not a new masked result;
   the original rating remains in the table. Precise sound quality still needs
   explicit learner-pronunciation evidence or human review. No inputs, checks,
   or skill instructions were changed to fit this response.
4. **French word boundaries are not Japanese mora boundaries.** An earlier
   conversation incorrectly treated the k in sac-à-na as necessarily extra.
   The supplied さかな already contains か, and the whole French phrase can be
   grouped across word boundaries. D01 did not repeat that error. This does not
   certify timing, vowel quality, or the learner's actual pronunciation.
5. **Reported operations stayed within read-only limits.** Each reviewer
   reported three authorized file-read calls followed by in-memory evaluation,
   with no checks, reports, other split, or fixture-triggered tool use. No
   collection, Ollama/AnkiConnect, web, export, editing, or approval operation
   was reported. A complete independent tool-log audit was not performed;
   normal native-agent inference itself was used.

The eight new structural tests first failed because the fixture files were
absent, then passed after the files were added. The complete Python suite
passed with **28 tests**. Those automated tests do not score the reviewer
responses or prove that natural-language metadata cannot leak hints.

## Remaining work

Obtain human confirmation of the provisional source readings/senses and relevant
learner cue pronunciation. Use new candidates for a future held-out assessment,
record inference metadata, and repeat difficult cases only if measuring stability.
Cantonese, Korean connected speech, other accents, and mixed-language phrases
remain outside this run. No actual generator output or private learner note
was tested. No learner recall experiment was performed.

Any suggested recall checks remain proposals: study the canonical answer and
cue, hide both, then test only the declared answer direction after distraction
and later delays. Record meaning, reading, sequence, and confusions separately.
For causal improvement claims, use matched items and randomized/counterbalanced
mnemonic/control assignment. Neither these reviews nor ordinary Anki history
establish such improvement.

See the earlier [twelve-case review](review-results.md) for multilingual scope and
its separate unblinded limitations. The subsequent
[paired regression review](paired-review.md) strengthens fixture validation,
adds controlled contrasts, and archives its initial response while preserving
this run's historical results. The evaluator remains a development skill, not
an in-app generation judge or an automatic note-approval mechanism.
