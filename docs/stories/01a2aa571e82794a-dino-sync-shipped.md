---
date: 2026-12-25
type: success
status: validated
related_specs:
  - ../specs/01a2aa571e8275e0-dino-sync.md
evidence_links:
  - ../emulator/two-badges.png
  - ../emulator/console.txt
  - ../../tools/emulator/run.mjs
---

# Success story: an AI-labelled badge picture becomes a working app

## Claim and bet

If the visible `mesh.send("*", ...)` → `on_mesh` → `ui.anim` idea from the tweet
is combined with small, explicit replicated state, two Solana OS badges can
share an animated dinosaur without a server owned by the app. The risky parts
were radio-free operation, ordering of simultaneous picks, packet loss, and
fitting four GIFs in the badge's memory budget.

## Evidence

- `tools/emulator/run.mjs` booted two instances of the official WebAssembly
  firmware, acquired distinct badge ids from the badge API, joined Wi-Fi and
  mesh channel 6, installed Dino Sync on both, and drove the parent page's
  hardware keys.
- A 1.8-second pause between a preview and SELECT left both shared states
  unchanged. SELECT on badge 01 moved both to dino 2. Two LEFT presses and
  SELECT on badge 02 then moved both to dino 4.
- CANCEL returned to the launcher; `lua run dino-sync` restored dino 4.
- No script errors, OOM, long callback or browser error appeared. The largest
  callback was 3,880 instructions against a 200,000 cap.
- A 23-cycle rapid switching stress probe peaked at 67,154 bytes of Lua heap
  with four preloaded 64×40 GIFs; the cap is 98,304 bytes. The two-badge
  verification run measured 63,111 bytes peak.
- The app compiles under the official store compiler `5.5.1-sol.1` (main.lua
  4,496 → 4,248 bytes, lib/sync.lua 2,960 → 2,249 bytes), and the 13 Lua tests
  also pass on the 32-bit official VM built from the same compiler sources.

## Reusable pattern

For small peer-to-peer state on a lossy broadcast mesh, send complete state
and never instructions. Add a Lamport clock and a deterministic tie-break,
repeat state on a quiet heartbeat, and keep a local preview separate from the
replicated value. Preload small assets instead of allocating a large decoder
inside a key handler.

## Limits

The test covers the official emulator, not RF range between physical badges.
The app is not submitted to the official App Store by this repository.

## Follow-up check

Re-run `npm run build`, `npm run test:emulator`, and the live smoke test after
changing `app/lib/sync.lua`, the message schema, or the Solana OS emulator
snapshot. On a real badge, repeat the two-badge SELECT test and read `lua mem`.
