# Tests

Structural tests should verify metadata, unique names, referenced files, and adapter consistency. Behavioral tests belong under `evals/`.

Run the structural and client-neutral installer tests with the Python standard library:

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
```

Installer tests use temporary source and destination directories; they do not
modify the user's installed skills or configure an agent client.

`test_mnemonic_fixtures.py` checks the synthetic Japanese input contracts,
kana-reading syntax, split integrity, separation of inputs from reviewer checks,
and single-variable pair isolation. Negative tests reject malformed field types,
nullability, enums, IDs, and permissions, including kana with trailing newlines.
Archive tests verify snapshot/response hashes and response rating structure.

These tests do not execute an evaluator, automatically grade explanation
language, verify linguistic correctness, or measure memory benefit. See the
[kana review procedure and results](../evals/skills/mnemonic-evaluator/kana-review.md)
and the [paired regression review and archived response](../evals/skills/mnemonic-evaluator/paired-review.md).
