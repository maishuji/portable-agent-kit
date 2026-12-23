# Evaluations

Use evaluations to check behavior, not only file syntax.

- `skills/<skill-name>/` should contain positive prompts, negative prompts, and a rubric.
- `agents/<agent-name>/` should contain representative tasks, expected outputs, permissions, and a rubric.

Keep slow or paid model evaluations separate from the default structural validation workflow.

Tooling study: [Strands Evals](strands-evals-study.md) as the grading layer for a skills benchmark.
Runner for that spike: [evals/bench](bench/README.md) (opt-in, uses agent usage).
