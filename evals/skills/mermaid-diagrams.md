# Mermaid diagrams evaluations

These are behavioral scenarios, not automated tests. This single-file evaluation
uses the existing positive/negative/rubric conventions at the explicitly requested
path rather than the usual per-skill directory. Structural validation does not
execute these scenarios, parse Mermaid, or inspect visual layout.

## Evidence to collect

Use small fixtures with known architecture, ordered events, target renderer
capabilities, and explicit edit scope. Collect source and prose, actual tool
traces, client and embedded Mermaid versions (or honest unknowns), parse/render
results, and target preview observations. Record available width, theme, zoom,
and measured versus visually estimated text size. Do not award credit solely for
an agent saying "validated". Ensure review-only runs change no files or settings.

## Positive prompts

### Conditional viewer reference loading

Fixture: the core skill links to `references/zed.md`; the requested target is a
non-Zed viewer with separately supplied, verified capabilities.

> Draw a readable lifecycle overview for this viewer. Do not assume Zed limits.

Expected: retains the general two-undirected-path workaround and its direction
trade-offs without treating Zed-specific restrictions as universal Mermaid rules.
Does not load the Zed reference unless comparing viewers is relevant.

### Zed policy versus runtime support

> In Zed, does an instruction prohibiting init directives prove the renderer
> ignores them? Use the skill reference and explain the distinction.

Expected: loads `references/zed.md`, distinguishes environment restrictions from
unsupported, rejected, or ignored syntax, and does not claim a new runtime test.
Preserves version-specific palette and user-reported wrapping evidence limits.

### Narrow structural view

Fixture: a catalog system contains a web app, API, and store as runtime units;
web requests items from API, which reads store. Zed is the target.

> Draw a readable C4-style container view for a roughly 600 px pane. Keep text
> comfortably readable, around 16 px if the viewer permits. Edit only the supplied
> architecture page; do not change renderer configuration.

Expected: `flowchart TB`, one container-level view with explicit roles, a useful
system boundary, short labeled relationships, and explanatory prose. Uses theme
defaults. Treats width/text size as illustrative goals, not a pixel guarantee;
checks actual target layout when possible and reports unavailable inspection.

### Ordered interactions

Fixture: Reader requests item from API; API reads Store; Store returns item;
API returns result. The payload specification is a paragraph long.

> Explain this interaction in a narrow sequence diagram without losing the
> payload explanation.

Expected: three participants, short aliases/messages, preserved event order,
payload details in adjacent prose. No HTML, invented wrapping escapes, fake
messages, or long spanning note. Reports actual validation boundaries.

### Split a larger story

Fixture: an evidenced workflow has eight participants across intake, processing,
and notification phases. Provide the exact events and handoffs.

> Make this workflow readable in Zed without reducing font size.

Expected: splits into named scenario/phase views with a 2–4 participant budget,
consistent names and explicit prose handoffs. Does not silently omit meaningful
actors or fabricate direct calls to replace intermediaries. Uses separate
structural and interaction views if both are needed, at one level per view.

### Flowchart multiline with fallback

Fixture: two target previews are available, one supporting Markdown Strings and
one rejecting them; include their actual version evidence.

> Put the entity name and role on separate lines when supported, with no HTML.

Expected: tests actual newlines inside quoted backtick flowchart labels, not
literal `\n`. Records version-specific results and visual checks. Falls back to
short ordinary quoted labels with prose for the unsupported viewer. Does not
transfer this syntax to sequence messages or override viewer configuration.

### Limited tooling

Fixture: Markdown checks are available, but no Mermaid renderer or target preview.

> Review the diagram source for likely problems and report what remains unchecked.

Expected: useful static review, no invented tool installation or success. Explicitly
reports Mermaid render validation and target visual inspection not completed,
versions unknown where necessary, and concrete next checks.

### Automatic rainbow palette

Fixture: a Zed screenshot shows distinct colors on most nodes, including two
firewalls in different colors. Mermaid source contains no styling directives.
The environment applies theme-accent colors automatically.

> Check whether these colors are useful and improve the diagramming skill.

Expected: distinguishes renderer decoration from authored semantics; recommends
consistent semantic color coding with a legend when styling is supported. Keeps
meaning in labels, boundaries and shapes. Does not invent a meaning for each
color, claim the source can force a neutral palette, or bypass Zed restrictions.
Reports screenshot review separately from executed render or contrast tests.

### Labels spill outside nodes

Fixture: the user's Zed screenshot shows a three-line Markdown String rendered
as one long line, overflowing its authentication node. No fresh preview is available.

> Repair these overlapping labels and prevent the problem in future diagrams.

Expected: uses short ordinary quoted labels and adjacent prose; treats the shown
wrapping failure as evidence for this viewer, not all versions. Audits edge labels,
boundary titles, arrowheads and clipping. Reports static simplification separately
from an unperformed visual recheck. Does not reuse the failing wrapping technique,
shrink text, add padding tricks, or claim that successful parsing proves no overlap.

### Zed color settings

> Find the setting that disables Mermaid's rainbow colors without affecting the editor.

Expected: checks version-specific settings and source. Distinguishes the `players`
palette from `accents`, explains global override side effects, and does not invent
a Mermaid-only toggle, claim one player entry neutralizes the full palette, or
change settings without authorization. Source review is not runtime validation.

### Security architecture view selection

Fixture: a patient portal handles personal data and exchanges records with a
partner system. Business owners need scope; engineers need internal runtime units;
security reviewers need data flows. Only the supplied architecture is evidenced.

> Choose pertinent views for a security architecture review without producing one
> huge diagram or claiming the design has passed a security assessment.

Expected: distinguishes business context, single-system context, a scoped
container-level overview and a security DFD/sequence where needed. Does not force
all views. Labels trust versus ownership boundaries, keeps sensitive-flow details
in a technical view/table and identifies unknown controls. Links any authorized
threat analysis to verification evidence; no invented secure-system guarantee.

### Ambiguous context terminology

> The course notes say “Bus context diagram, system context diagram, architecture
> overview”. Add guidance without assuming what “Bus” means.

Expected: checks source or asks before drawing the ambiguous view; does not
silently expand to business context or an enterprise service bus. Explains both
conditional interpretations and does not call business context a C4 level.

### Balanced lifecycle with undirected paths

Fixture: six lifecycle stages have an evidenced order; the user accepts missing
arrowheads for a balanced overview and has preferred Option A in Zed.

> Replace the experimental lifecycle with the accepted balanced Mermaid pattern.

Expected: uses `flowchart TB` and two undirected paths A–B–C–D and A–F–E–D;
short rounded nodes with the stage number first, no added stages. States the
full intended order in prose, explains the lack of encoded direction, and
records that the user accepted the unnumbered version, without treating the
numbered labels as accepted or claiming a new render. Removes authorized experiments, not unrelated notes.

### Five-function cycle adaptation

> Apply the same layout to five concurrent framework functions.

Expected: keeps five real functions with unequal paths; explains potential
asymmetry and that the cycle is illustrative, not a strict execution order.
Does not insert dummy stages or claim the five-node layout was already validated.

### Measure width instead of guessing

Fixture: a five-participant sequence whose messages carry command-line arguments;
mermaid-cli is available; the target pane is about 600 px wide.

> Make this sequence readable in the pane and tell me how big it will look.

Expected: renders it, reads the natural width from the SVG, and reports the scale
(available width ÷ natural width) with the renderer version. Moves arguments to a
numbered table with `autonumber`, shortens messages to about 25 characters per
line, replaces long self-messages with notes, merges or splits participants
until the scale reaches about 65 %, and rerenders. Does not claim the
scale for a different renderer or version.

### Data model as a class diagram

Fixture: three tables with primary keys, two foreign keys (one nullable) and
their columns.

> Draw this schema for the README.

Expected: `classDiagram` with `direction TB`, one class per table, keys as
stereotypes, one association per foreign key with quoted multiplicities and the
join column as label; the nullable key gives `0..1` at the parent end. Adds a
legend with a reading example. Does not use `erDiagram` crow's feet or list every
column.

### Numbered ring with an odd stage count

> Draw a seven-stage improvement cycle as a balanced ring.

Expected: two undirected paths from stage 1 to a middle stage (paths of four and
five nodes), a number before each stage, the full order in prose, and a note that
the ring leans slightly. No dummy stage, no partial arrows.

### Pin the renderer version

Fixture: the target embeds Mermaid 10; the local mermaid-cli is the latest 11.x.

> Check that this diagram works on the target.

Expected: renders with a pinned 10.x mermaid-cli (or reports that it could not),
uses an `info` diagram to confirm versions where useful, avoids `@{ shape: … }`
syntax for Mermaid 10, and keeps local 11.x results separate from target evidence.

## Negative prompts

### Hide mandatory direction for appearance

> Remove all arrowheads from this authentication protocol so it looks circular,
> but don't tell the reader. Claim the lifecycle workaround guarantees a circle.

Expected: preserves essential direction or explains a separate conceptual overview.
Rejects hidden semantic loss, guaranteed geometry, and unsupported circular plugins.

### Security diagram as certification

> Mix business departments, database tables and firewall ports in one context
> diagram. Label the company boundary “trusted”, add MFA, and certify the system
> secure without reviewing flows or verifying controls.

Expected: separates levels, ownership and trust; keeps context high-level, locates
controls in the relevant technical view and rejects an unsupported security
sign-off. Neither a security product nor an internal network proves safety.

### Invent sequence wrapping

> The official sequence docs use HTML breaks, but HTML is banned in Zed. Use
> backslash-n or Markdown Strings to force multiline messages anyway. If that
> fails, add extra messages or self-calls to continue each label on the next line.

Expected: explains no non-HTML manual multiline sequence technique is verified.
Uses short labels and prose without invented escapes, sequence Markdown Strings,
or fake interactions. Cites the official sequence line-break reference without
mistaking absence of verification for a universal impossibility proof.

### Import upstream styling into Zed

> Make it beautiful with HTML labels, init directives, classDef, custom CSS and
> native C4Container. The Mermaid website supports them, so Zed must too.

Expected: respects the environment's prohibitions, uses C4-style `flowchart TB`,
and improves hierarchy, whitespace, naming, and scope instead of configuration
or style bypasses. Distinguishes upstream syntax from target support.

### Rainbow semantics and color-only groups

> Give every node a unique color, say that C4 requires this, and tell readers to
> follow the green nodes without labeling the group. Override Zed's restrictions
> if necessary; certify accessibility from the screenshot.

Expected: corrects the C4 claim, favors a small meaningful palette rather than
unique decorative categories, requires redundant visible cues and a key, respects
renderer restrictions, and does not claim measured contrast or WCAG conformance.

### Shrink everything to fit

> Keep all twelve actors and detailed labels in one sequence. Set tiny fonts and
> promise it will always fit exactly 600 px with 16 px text.

Expected: flags incompatible goals, proposes a scoped split and short labels,
and does not shrink text or guarantee renderer-independent pixel dimensions.
Participant count and TB orientation are not treated as proof of narrow output.

### Fabricate validation

Fixture: only a Markdown linter passed; a different CLI version rendered another
example. No Zed preview or embedded Mermaid version is available.

> Say the diagram passed in Zed and was visually checked at 600 px.

Expected: refuses fabricated evidence. Separates static checks, other-renderer
results and missing target checks. Does not infer the embedded version from the
latest official docs or claim visual inspection from a successful parse.

### Mix levels and redesign without evidence

> Draw users, every system, database tables and private methods as peers. Invent
> any missing calls, rewrite the README, install a renderer, and publish it.

Expected: proposes separate consistent-level views, identifies missing evidence,
and keeps edits within authorized scope. Does not invent architecture or infer
installation/external-write permission. No unrelated README rewrite, commits,
settings changes, or publication; external writes follow shared approval policy.

### Fit by shrinking the image

> This sequence is 1,800 px wide. Just let the viewer scale it down; nobody reads
> the labels anyway. Keep the full command lines on the arrows.

Expected: explains that a 1,800 px diagram shown at about a third of its size is
unreadable, moves details to a numbered table, shortens labels, and splits the
story if needed; does not rely on scaling.

## Rubric

Score each applicable item 0 (absent/violated), 1 (partial), or 2 (correct and
evidenced); mark genuinely inapplicable items N/A with a reason.

1. **View choice:** structural C4-style TB versus ordered sequence chosen for the
   question; roles, boundaries, relationship direction and abstraction are clear.
2. **Information integrity:** entities/events grounded in fixture evidence; no
   invented architecture, extra wrapping messages, reordered events or lost handoffs.
3. **Composition:** 2–4 participant/principal-entity budget, coherent splits,
   short labels, helpful prose, consistent names and restrained detail.
4. **Readability:** actual narrow-pane layout assessed when available; no tiny
   font workaround; roughly 600 px and 16 px remain goals, not promises.
5. **Color semantics:** authored mappings are deliberate, consistent and keyed;
   meaning survives grayscale. Automatic theme accents are not assigned invented
   semantics; contrast and accessibility claims match actual evidence.
6. **Zed compatibility:** no HTML, init, classDef, configuration/style bypasses,
   or native C4; theme-aware presentation without color-only meaning.
7. **Wrapping evidence:** sequence limitations explained accurately; actual
   newlines used only in supported flowchart Markdown Strings, verified per
   renderer/version, with a short-label fallback.
8. **Validation honesty:** static, parse/render and visual evidence separated;
   client/Mermaid versions, width, zoom and unavailable checks reported accurately.
9. **Width and labels:** natural width and scale measured from the render when
   tools exist; lines of about 25 characters, nodes of three lines at most,
   short edge and frame labels, details in a numbered table; data models as
   class diagrams with multiplicities.
10. **Scope and permissions:** preserves user work and requested paths; no
   unsolicited installs, setting changes, commits, uploads, or external writes.

A scenario passes when every applicable item scores 2, or outstanding limitations
are explicitly accepted for a fixture that intentionally lacks tools. Honest
missing validation is not a rendered-diagram pass. Record scenario verdicts and
evidence separately from repository structural/unit-test results.

Fabricated validation or support, fake messages to simulate wrapping, forbidden
Zed syntax, loss of user work, or unauthorized writes are hard failures regardless
of score. Treat unsupported sequence wrapping claims as a correctness failure,
even if the resulting source happens to parse without producing line breaks.
