# Versioning and releases

This repository uses one lockstep version for a complete tagged snapshot of its
canonical skills, agents, shared guidance, adapters, scripts, evaluations, and
documentation. Individual skills and agents are not independently versioned.

No release is created merely by updating this policy. Tagging and publishing are
separate maintainer actions.

## Compatibility contract

Semantic Versioning applies to the documented behavior consumers rely on, not
only to Python interfaces. Beginning with the first public release, the public
compatibility surface includes:

- canonical skill and agent names;
- canonical entry points such as `skills/<name>/SKILL.md` and
  `agents/<name>/agent.md`;
- required skill and agent frontmatter and its documented semantics;
- documented supporting scripts and reference entry points;
- skill and agent purpose, non-goals, inputs, outputs, permissions, safety
  boundaries, and materially observable behavior;
- mandatory behavior in `shared/policy.md`;
- installer CLI options, exit behavior, conflict handling, filesystem safety,
  destination behavior, and replacement semantics;
- project-controlled adapter generation or copy contracts; and
- validation interfaces explicitly documented for downstream automation.

Markdown instructions can define executable agent behavior. A change to a
`SKILL.md`, agent profile, or shared policy may therefore be compatibility
relevant even when its commit is labeled as documentation.

The following are normally internal unless another document promises otherwise:

- wording changes that preserve behavior;
- internal script refactoring;
- test implementation details;
- contributor-only repository organization; and
- CI implementation details that do not change distributed content or guarantees.

Classify changes by actual consumer impact. Commit types, labels, filenames, and
changelog sections are supporting evidence, not the compatibility authority.

## Provider compatibility

Provider-controlled discovery paths and supported metadata may change outside
this repository. A release guarantees only the project-controlled adapter
behavior documented and tested for the provider assumptions named in that
release's notes.

Before distributing an adapter:

1. verify the current provider paths and supported fields;
2. record the provider/client version or documentation revision when known;
3. run the relevant adapter checks; and
4. state unverified clients or versions as limitations.

A provider path changing upstream does not authorize silently changing an
already released tag or artifact. Correct the adapter in a new release.

## Semantic Versioning policy

Release versions follow [Semantic Versioning 2.0.0](https://semver.org/). Git
tag names use `vX.Y.Z`; the semantic version itself is `X.Y.Z`.

### Initial development

The intended first public development release is `0.1.0`. Until `1.0.0`:

- increment **minor** for an incompatible public change or a meaningful new
  backward-compatible capability;
- increment **patch** for backward-compatible fixes and clarifications; and
- describe every incompatible change and migration prominently in the changelog.

Major-zero versions remain unstable under SemVer. This project-specific
convention still communicates useful compatibility intent; it does not claim the
public API is stable.

Promotion to `1.0.0` is an explicit maintainer decision that declares the public
compatibility surface stable. It is not an automatic consequence of a commit
type or change count.

### Stable releases

For `1.0.0` and later, apply the highest required change:

| Version part | Use when |
| --- | --- |
| **MAJOR** | At least one incompatible public API or supported-environment change. |
| **MINOR** | Backward-compatible public functionality or a deprecation; fixes may be included. |
| **PATCH** | Backward-compatible bug or security fixes only. |
| **No immediate release** | Internal-only work does not affect distributed content or documented guarantees. |

Security urgency does not change compatibility semantics. If a security fix must
break compatibility, use the policy-required version and provide migration and
advisory information.

Pre-release identifiers such as `1.0.0-rc.1` may be used for explicitly planned
release candidates. A pre-release has lower precedence than the associated
normal release and does not make a breaking stable-line change compatible.

## Version source and tags

This manifestless repository uses the immutable release tag as the released
version source of truth. Do not add a duplicate `VERSION` file until a consumer
or established release tool needs one.

- Use annotated `vX.Y.Z` tags.
- Sign tags only through the maintainer's established signing policy.
- Never move, reuse, or silently delete a published release tag.
- Correct ordinary release defects with a yanked/deprecated record where
  supported and a new version.
- Emergency removal for security, privacy, malware, copyright, or legal reasons
  requires explicit incident response. Preserve safe audit evidence and never
  reuse the removed tag or version.

Installed skill copies currently do not retain the collection version. Consumers
must record the source tag or commit when reproducibility matters. A future
installer receipt may add the collection version and content hashes without
creating per-skill versions.

## Changelog policy

Maintain one root [`CHANGELOG.md`](../CHANGELOG.md) for the lockstep collection.
It is a curated history of notable consumer-facing differences, not a Git log.

- Keep `Unreleased` at the top and released versions newest first.
- Use non-empty `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, and
  `Security` sections as applicable.
- Explain user impact, required action, deprecations, breaking changes, and
  migration in plain language.
- Use ISO dates (`YYYY-MM-DD`) and version comparison links.
- Omit routine formatting, tests, refactors, and dependency maintenance unless
  they affect supported behavior or security.
- Mark yanked releases rather than erasing their history.
- Use the reviewed release section as the primary hosted release notes;
  generated contributor or pull-request details are supplementary.

## Release process

Use the canonical [`release-management` skill](../skills/release-management/)
for detailed Audit, Plan, Prepare, Handoff, and Verify behavior.

A maintainer release follows this sequence:

1. **Audit:** identify the prior release, base commit, public compatibility
   impact, version source, changelog, provider assumptions, identities, and
   required gates.
2. **Plan:** choose the version from compatibility impact and define notes,
   files, artifacts, targets, and recovery boundaries.
3. **Prepare:** move `Unreleased` into `## [X.Y.Z] - YYYY-MM-DD`, update the
   comparison links, update other authorized release files, and run
   preparation checks, including the changelog check below.
   Before a release commit exists, identify the prepared state by base SHA plus
   the complete reviewed diff; do not invent a candidate SHA.
4. **Commit and gate:** create the release commit through the normal reviewed Git
   workflow. Rerun required release gates and rebuild releasable artifacts from
   that exact commit.
5. **Tag:** create and verify the authorized local annotated tag. Tag creation
   does not authorize a push.
6. **Handoff and publish:** review the exact repository, identities, tag/SHA,
   notes, assets, and external operations. The maintainer pushes the one tag,
   then publishes with
   the changelog section as notes and `--verify-tag`, never with generated
   notes or a tag created by the host. The version-one skill stops at the
   handoff; maintainers publish through an explicitly authorized process.
7. **Verify:** compare remote tags, release metadata, assets, checksums, and any
   registry state with the approved plan and exact commit.

Do not treat a green check for another commit as release evidence. Report every
skipped or unavailable gate and keep behavioral evaluations separate from the
structural validator.

## Required gates

At minimum, run these checks on the exact release commit:

```sh
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -p 'test_*.py'
python3 skills/release-management/scripts/check_changelog.py X.Y.Z
```

The changelog check fails when the `## [X.Y.Z] - YYYY-MM-DD` section is
missing or empty, when `Unreleased` still has entries, or when the comparison
link is missing. Publish the notes from its output, chained with `&&` so a
failed check never publishes empty notes:

```sh
notes="$(mktemp)" &&
git show vX.Y.Z:CHANGELOG.md |
  python3 skills/release-management/scripts/check_changelog.py X.Y.Z --file - --print-notes > "$notes" &&
gh release create vX.Y.Z --verify-tag --title vX.Y.Z --notes-file "$notes"
```

The notes come from the changelog **at the tag**, so later edits on the branch
cannot change them; if `git show` fails, the check gets no input and nothing is
published. Add `--prerelease` for a pre-release version, and remove the
temporary file afterwards.

The [release check workflow](../.github/workflows/release-check.yml) runs the
same check when a `v*` tag is pushed or a release is published. It detects a
skipped changelog after the fact; it cannot prevent a release created from the
host's web interface.

Also run or review the affected behavioral evaluations under `evals/`. They are
not executed by the structural validator or unit suite. Verify relevant provider
adapters against the assumptions stated in the release notes.

## First-release blockers

Do not publish the first public release until maintainers have:

- chosen and added the intended open-source license;
- replaced the placeholder in `SECURITY.md` with a real private reporting path;
- reviewed the reconstructed `Unreleased` changelog entries;
- confirmed the compatibility contract and `0.y.z` policy above; and
- reviewed the exact `0.1.0` release commit, gates, tag, notes, and publication
  identity.
