# Ecosystem version sources

Use this reference during the Audit and Plan modes in [`../SKILL.md`](../SKILL.md). It is a discovery aid, not permission to change every version-looking value.

## Discovery rules

1. Read repository instructions, release documentation, CI, and publishing configuration before selecting a version source.
2. Identify each independently released package and the tool that builds or publishes it.
3. Trace indirection: a manifest may inherit, import, generate, or receive its version from another file or CI input.
4. Choose the source already treated as canonical by project policy and tooling. If policy and behavior disagree, stop and report the ambiguity.
5. Update only that source plus generated or synchronized files required by the existing workflow. Never introduce a second source of truth merely for release preparation.
6. Treat lockfiles, generated metadata, package filenames, changelogs, tags, and provider release records as consistency evidence unless project policy explicitly makes one authoritative.

## Common locations and checks

| Ecosystem | Inspect first | Resolve before editing |
| --- | --- | --- |
| Rust / Cargo | `Cargo.toml`: `[package].version`; workspace `[workspace.package].version`; `version.workspace = true` | Determine whether crates release together or independently. Do not edit inherited crate versions separately. Treat `Cargo.lock` as derived unless project policy says otherwise. |
| Node.js | `package.json` `version`; workspace package manifests; release-tool configuration | Determine fixed versus independent workspace versions and whether a release tool owns updates. Lockfile package metadata may need regeneration but should not become a separate authority. |
| Python | `pyproject.toml` `[project].version`; `dynamic = ["version"]`; build-backend configuration; legacy `setup.cfg` or `setup.py` | For dynamic versions, follow the configured attribute, VCS-tag, generated-file, or backend source. Do not add a static `project.version` beside it. |
| Go | `go.mod` module path; repository or module tags | Go modules commonly have no manifest version. Use tags as the authority. For major version 2+, verify the `/vN` module-path rule; for modules in subdirectories, verify the repository's module tag prefix. |
| Java / Maven | `pom.xml` project or parent `<version>`; version properties such as `${revision}`; multi-module parent POM | Follow inheritance and property resolution. Distinguish the project version from dependency and plugin versions. Use the repository's existing Maven version workflow. |
| Java / Gradle | `version` in `build.gradle` or `build.gradle.kts`; `gradle.properties`; convention plugins; CI parameters | Determine whether a root value applies to all projects or whether publications are independent. Do not duplicate an injected or centralized version in each subproject. |
| .NET / NuGet | Project files such as `*.csproj`; `Directory.Build.props`; `Version`, `VersionPrefix`, or `PackageVersion`; CI/versioning-tool configuration | Establish property precedence and whether the version is calculated from Git. Do not confuse assembly/file informational versions with the package authority. |
| Ruby / RubyGems | `*.gemspec`; `Gem::Specification#version`; commonly required `lib/**/version.rb`; release-task configuration | Follow the value referenced by the gemspec. Do not hard-code a second value when the gemspec imports a version constant. |
| PHP / Composer | `composer.json`; VCS tags; release automation | Composer packages commonly derive versions from VCS tags and omit the optional `version` field. Do not add it unless project policy requires it; if present, verify whether it is intentionally authoritative. |
| Dart / pub | `pubspec.yaml` `version` | Confirm whether build metadata is allowed by the target channel and whether platform-specific build files are derived from `pubspec.yaml`. |
| Helm | `Chart.yaml` `version` and `appVersion`; dependency charts; chart-release configuration | `version` identifies the chart package. `appVersion` identifies the packaged application and need not match or use SemVer. Update each only for its own release scope. |
| Manifestless repository | Release policy, immutable Git tags, changelog, release automation, prior releases | Prefer the immutable tag as the version source when no consumer or tool needs a version file. Do not create a manifest solely to store a duplicate version. |

## Examples

- A Cargo workspace with `version.workspace = true` has one inherited manifest authority; update the workspace value, not every crate.
- A Python project with `dynamic = ["version"]` and a VCS-versioning backend gets its version from repository state; adding a static version creates a conflict.
- A Go module with no version field is normal. Validate the intended module path and tag rather than inventing a version file.
- A Helm chart can validly release chart `2.4.0` with application `8.1.3`; agreement is not required unless project policy requires lockstep versions.
- A manifestless documentation or automation repository can use tag `v1.3.0` as its sole version authority while keeping the corresponding changelog section synchronized.

## Decision record

For each release unit, record:

```text
Release unit:
Canonical version source:
How it is resolved:
Derived files or metadata:
Expected tag:
Evidence from project policy/tooling:
Unresolved ambiguity:
```

Fail closed when two files or tools both appear authoritative. Ask the maintainer to choose or document the precedence instead of silently synchronizing competing sources.
