# Release Process for mcp-zatca-sa

This document describes how to release a new version of `mcp-zatca-sa` to PyPI and the official MCP registry.

## One-Time Setup Requirements

**PyPI Trusted Publishing:**
PyPI publishing is fully automated via OIDC (no token stored). The Trusted Publisher is configured on PyPI under `cmendezs/mcp-zatca-sa`, workflow `publish.yml`, environment `pypi`. No `.env` or secret needed.

**MCP Publisher CLI:**
Binary installed at `~/.local/bin/mcp-publisher` (already in `PATH`). To update:
```bash
curl -L "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_darwin_arm64.tar.gz" \
  | tar xzf - -C ~/.local/bin/
```

**MCP Registry Authentication:**
Authenticate once with GitHub (device flow):
```bash
mcp-publisher login github
```

## Release Steps

**Step 1, version bump:** update `version` in `pyproject.toml`, `src/mcp_zatca_sa/__init__.py` and `server.json` (top-level and `packages[].version`). If the release needs a newer `mcp-einvoicing-core`, publish core first and raise the floor in `pyproject.toml`.

**Step 2, commit, tag and push:**
```bash
git add pyproject.toml server.json src/mcp_zatca_sa/__init__.py CHANGELOG.md
git commit -m "release: v{VERSION}: {summary}"
git push origin main
git tag v{VERSION}
git push origin v{VERSION}
```
GitHub Actions publishes to PyPI automatically on tag push.

**Step 3, MCP registry:**
```bash
mcp-publisher publish
```

## Changelog

Release notes live in [`CHANGELOG.md`](CHANGELOG.md) (Keep a Changelog + SemVer).
Update the `[Unreleased]` section there as part of each change; on release, move
those entries under the new version heading.

---

## Notes

- The MCP registry does **not** sync automatically with PyPI or GitHub: step 3 is required for every release.
- The `server.json` description field must be **≤ 100 characters**.
- PyPI rejects re-uploads of the same version: always bump before tagging.
