# Check that a published MCP server still serves the same tool list

A package version cannot change once it is on npm or PyPI. What it installs can: its SDK and schema libraries are resolved anew by every install, and they write part of each tool definition. In a study of 30 December 2026 we installed the same version of 150 working MCP packages twice, once with the dependencies of its release day and once with today's. All 150 started both ways. 38 of them served another tool list, 28 of 46 on PyPI and 10 of 104 on npm. The tool names were the same; the titles, the description text, the parameter descriptions and two SDK members were not.

This check tells the author of a server when that happens to a version that is already published. It runs in your own CI on your own package. Nothing is sent anywhere.

## Try it

Extract the ZIP and open `mcp-same-version-ci/` in a terminal. Python 3.9 or later, no packages to install.

```bash
python3 same_version.py demo
```

The demo passes when two captures of the release day match and the capture of a later day does not. Its report lists, for each tool, every member that differs, and the libraries the two installs resolved in different versions.

| Check | Exit code | Meaning |
| --- | ---: | --- |
| Release day twice | 0 | The same list |
| Release day and a later day | 1 | The list changed: 2 tools, 3 libraries moved |
| Release captures that disagree, or input that cannot be read | 2 | Fix the input first |

The server in the demo is made up. Its three snapshots have the shapes the study recorded most often: a `title` made from the tool's name appears, parameter notes leave the description for the parameters' own `description`, schema titles go, `_meta._fastmcp` becomes `_meta.fastmcp`, and `additionalProperties: false` is added.

## Use it for your server

Keep `same_version.py` in your repository, for example under `ci/mcp/`.

**On the day you release.** Install the released version into an empty folder and capture what it lists, twice. Commit both files. Two captures show that the list is stable from one start to the next; if they differ, the later comparison would prove nothing.

```bash
pip install --target ./fresh "my-mcp==1.4.0"
PYTHONPATH=./fresh python3 ci/mcp/same_version.py capture --subject pypi:my-mcp --release 1.4.0 \
  --site ./fresh --out ci/mcp/release-1.json -- python3 -m my_mcp
PYTHONPATH=./fresh python3 ci/mcp/same_version.py capture --subject pypi:my-mcp --release 1.4.0 \
  --site ./fresh --out ci/mcp/release-2.json -- python3 -m my_mcp
```

For an npm package, install with `npm install --prefix ./fresh --omit=dev my-mcp@1.4.0`, pass `--subject npm:my-mcp --site ./fresh`, and start the file your package's `bin` points to with `node`.

**Every week after that.** Install the same version afresh, capture, compare. `workflow.yml` in this folder is a GitHub Actions job that does it; put the released version in `ci/mcp/release.txt`.

```bash
python3 ci/mcp/same_version.py compare ci/mcp/release-1.json ci/mcp/release-2.json today.json
```

Exit code 1 fails the job and leaves the report in its log. `librariesMoved` names the SDK and schema libraries that are now installed in another version: `mcp`, `mcp-types`, `fastmcp`, `fastmcp-slim`, `pydantic`, `pydantic-core`, `@modelcontextprotocol/sdk`, `@modelcontextprotocol/server`, `@modelcontextprotocol/core`, npm's `fastmcp`, `zod` and `zod-to-json-schema`. It is there when both captures were made with `--site`.

What to do with a change is your decision. Pinning the SDK in your package's dependencies and releasing keeps the list where you reviewed it. Releasing with the new list makes the change a version your users can see.

## What it covers

- A server that speaks MCP on stdio and answers `initialize`. The script asks for revision `2025-06-18` and records the revision the server answers with. It follows `nextCursor` through every page.
- The definitions the server lists. It does not call a tool, and it does not show whether a tool behaves differently.
- A capture runs your server on the machine where you start it. Use it for a package you would run there anyway.
- A server that needs credentials to start has to get them in your CI, as it does for your tests.

## Checked

On 30 December 2026, in a gVisor sandbox with Python 3.12: `mcp-server-time` 2026.12.25, installed afresh with `pip install --target`, was captured twice (3 tools, revision `2025-06-18`, `mcp` 2.4.1, `pydantic` 2.14.4) and the two captures compared as the same. `mcp-server-git` 2026.12.25 exited before it answered in that image, which has no `git`: exit code 2, and no snapshot was written.

## Evidence and licence

The numbers above are from the HISTOR dependency study of 30 December 2026: https://histor.modelmarket.dev/datasets/mcp-dependency-drift-2026-12-30/ . HISTOR records the same thing for every package it reads since version 0.14.35: each run lists these libraries, and a change names the ones that moved.

The files in this folder are under the MIT License (`LICENSE-HISTOR`).
