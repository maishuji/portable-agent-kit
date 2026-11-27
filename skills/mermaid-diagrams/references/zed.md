# Zed renderer notes

Read this reference when Zed is the target viewer. These notes distinguish
instructions imposed by the working environment, version-specific source review,
and user-reported preview observations. They are not universal Mermaid rules.
Recheck the installed client and embedded renderer when behavior matters.

## Environment restrictions versus renderer support

The environment in which these notes were collected explicitly prohibited inline
HTML (including HTML line breaks), `%%{init}%%` directives, and `classDef` in
Mermaid output, and asked the agent to let the viewer apply its theme. Follow
those restrictions when applicable; do not bypass them through frontmatter, CSS,
or injected styling. A prohibition is not proof that every Zed version ignores,
rejects, or cannot parse the construct. Do not infer technical support from an
instruction alone.

Native Mermaid `C4Context`, `C4Container`, and `C4Component` were outside the
supported diagram-type set exposed in that environment. Use C4-style flowcharts
there. Upstream syntax documentation does not establish target support. Likewise,
do not assume `block-beta`, circular-layout plugins, or Graphviz code fences
render in Zed without checking the actual target.

## Wrapping and overflow

A user-provided Zed screenshot of a cybersecurity authentication flow showed
Markdown String labels collapsing to one line and overflowing their nodes. This
is evidence for that preview, not proof that every Zed version fails multiline
labels. Prefer short ordinary quoted labels for that target until a fresh preview
establishes working wrapping. Put questions, methods, and qualifications in prose;
do not repeat a technique already shown to fail in the same viewer.

- **Sequence:** official line-break documentation shows `<br/>` for message/note
  breaks and actor aliases. Under the no-HTML restriction, no manual non-HTML
  multiline technique has been verified. Do not invent `\n`, copy flowchart
  Markdown Strings into sequence syntax, or add messages/self-calls to fake
  wrapping. Shorten labels and split genuine scenarios instead.
- **Flowchart:** official Markdown Strings support actual source newlines inside
  double-quoted backtick labels. That is not a literal backslash-n escape or a
  sequence-label feature. Verify embedded-version behavior in the actual viewer.
  If wrapping fails, use short quoted labels and prose rather than bypassing
  applicable styling restrictions. Automatic wrapping guarantees no fixed width.

## Theme and color observations

Zed in the inspected environment applied automatic theme-accent colors. A rainbow
screenshot therefore does not establish author-defined semantic categories.
Source review of Zed v1.30.2 found Mermaid accents drawn from the theme's `players`
palette, not its separate `accents` array. No Mermaid-only monochrome switch was
found in the inspected settings and rendering path. This is source-review
evidence, not a runtime settings test or a claim about every version.

Theme-wide `theme_overrides.<theme>.players` is a potential workaround with other
editor effects, not a verified complete grayscale recipe. Recheck support before
recommending settings and never modify them without permission. Do not claim one
player entry neutralizes the entire palette.

When the viewer controls colors, retain semantic labels and boundaries and report
the palette limitation. Do not promise recoloring through node order/IDs or switch
diagram types just to manipulate colors. Renderer/theme changes and separately
styled exports require explicit authorization and supported tooling.

## Lifecycle workaround: preview evidence

The user preferred the two-undirected-path pattern (Option A) in a Zed
cybersecurity-notes preview and selected it for the final diagrams. This is
user-reported acceptance of the six-node example in the
[main skill](../SKILL.md#circular-and-lifecycle-diagrams), not measured geometry,
a universal renderer guarantee, or validation of the five-node adaptation.
The accepted example had unnumbered labels; the numbered stages now in the main
skill are a later change that this acceptance does not cover. Recheck changed
labels and stage counts. Do not retry crossed-node subgraph
direction tricks after they fail in the target.

## Sources and validation boundary

Existing research was recorded as checked on 2026-11-26; this reorganization does
not constitute a new source check or runtime/visual validation.

- [Zed v1.30.2 Mermaid theme construction](https://github.com/zed-industries/zed/blob/v1.30.2/crates/markdown/src/mermaid.rs): source-reviewed palette mapping.
- [Zed theme overrides](https://zed.dev/docs/themes#theme-overrides): global customization, not a Mermaid-only toggle.
- [Mermaid sequence line breaks](https://mermaid.js.org/syntax/sequenceDiagram.html#line-breaks): upstream HTML-break syntax.
- [Mermaid flowchart Markdown Strings](https://mermaid.js.org/syntax/flowchart.html#markdown-strings): upstream newline and wrapping behavior.
- [Mermaid native C4 syntax](https://mermaid.js.org/syntax/c4.html): upstream syntax, not evidence of Zed support.

Report source inspection, renderer execution, and target visual inspection
separately, following the [main validation workflow](../SKILL.md#validation-and-handoff).
