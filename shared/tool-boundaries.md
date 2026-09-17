# Tool boundaries

Use abstract capabilities in neutral profiles:

- `read-only`: inspect files and return findings without changing them;
- `web-research`: gather current information and cite sources;
- `file-editing`: make scoped changes inside the assigned workspace;
- `code-execution`: run bounded validation or transformation commands; and
- `external-write`: send messages, publish changes, or mutate external systems.

Provider adapters map these capabilities to concrete tools and permissions. A neutral profile should not assume that every client provides the same tools.
