---
name: graphify-code-context
description: "Look up existing code in the Graphify knowledge graph. Use before planning, writing, changing, debugging or reviewing code: find definitions, callers, dependencies, change impact and linked tests."
---

# Graphify code context

Use the Graphify MCP server (https://api.graphify.com/mcp) before writing or changing code. Its tools may carry a prefix such as `mcp__Graphify__` or `mcp__graphify__`.

1. Take owner/name from `git remote get-url origin` and pass it as `repository_id`. `list_repositories` shows which repositories are queryable.
2. Before designing: `query_graph` for how something works, `graphify_find` for where a symbol is defined.
3. Before changing a symbol: `graphify_callers` and `graphify_impact`.
4. Before finishing: `graphify_tests_for` to find the tests to run.

Results carry `commitSha`. Compare it with `git rev-parse HEAD` and read local files for anything newer or uncommitted.

If the server is not connected, needs sign-in, or the repository is not indexed, say so once, then continue with local search. Do not claim that Graphify was used.
