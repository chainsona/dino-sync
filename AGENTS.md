# Dino Sync repository instructions

Scope: this repository only.

## Purpose

A Solana OS badge app rebuilt from the Dino Sync concept in
[`x.com/HeyAndyS/status/2120597274589839454`](https://x.com/HeyAndyS/status/2120597274589839454).
It shares animated dinosaur cards between badges over the Solana OS mesh.

## Commands

```sh
npm ci
python3 -m pip install -r requirements-dev.txt
npm run build
lua tests/run.lua
python3 tests/check_assets.py
npm run test:site
npm run test:emulator
npm run test:security
```

`npm run test:emulator` boots two copies of the official WebAssembly firmware
and needs a local Chromium or Chrome; set `CHROME` if it is not found. It uses
Solana's public badge API to acquire ephemeral emulator identities.

## Rules

- Keep the app manifest at `mesh` and `led` only unless a new feature needs
  another permission and the spec/readme explain why.
- Keep bundled app paths lowercase, short, and within the Solana OS package
  limits. Test changes with `tests/check_assets.py`.
- Never commit emulator claim URLs, session secrets, personal paths or `.env`
  files. `tools/emulator/run.mjs` curates console output for this reason.
- Treat mesh messages as untrusted display input: validate protocol version,
  dino range and integer clocks, and never send a wallet secret over the mesh.
- Re-run the two-badge firmware test after changing the clock/tie-break,
  heartbeats, app install layout or animation loading.
- Document behaviour changes in `docs/specs/`, update stories with actual
  evidence, and keep `docs/index.md` current.
- Stage explicit paths, commit with a single-line conventional message, and
  push/deploy through the Pages workflow only when the user asks.
