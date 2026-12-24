# ADR-003: Keep every source file unchanged and identify it by its content

Status: Accepted, 2026-11-13 (recorded 2026-12-22). Folder layout and file names updated by [ADR-014](ADR-014-raw-schema-paths.md)
Feature: F04 Acquisition and manifest (PRs [#16](https://github.com/Liao993/trippilot/pull/16), [#17](https://github.com/Liao993/trippilot/pull/17), [#18](https://github.com/Liao993/trippilot/pull/18)), first used by Bronze in F05 (PR [#20](https://github.com/Liao993/trippilot/pull/20))

## Context
A publisher can replace a file without changing its name. If the pipeline only knows a path, nobody can say later which version of the data produced a table.

## Decision
- Check each file, compute its SHA-256 hash, and copy it once to a landing path that contains the hash. A landed file is never overwritten.
- Record its source, snapshot, hash, licence and landing path in `ops.source_file_manifest`.
- Bronze reads only the landed file named by the manifest, and checks its hash, size and header first.

## Alternatives
- **Read the uploaded file from a fixed path.** This is how the first version worked. Replaced because it skips the identity checks. The last notebooks that did it were removed in F07.5.
- **Let files be registered from inside the landing folder.** Rejected in F07.1 because it weakens the rule that landed files never change.

## Consequences
- Any row can be traced to the exact file it came from.
- The same file can be sent twice without creating a second copy. A corrected file gets its own record.
- A mistake in a manifest record cannot be edited away. It needs a documented new record. The licence text and some download times are open items for this reason.
- Each corrected version uses more storage.
