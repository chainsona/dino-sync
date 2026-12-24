# Dino Sync

[![Lua state tests: 13](https://img.shields.io/badge/Lua%20state%20tests-13-83FFD7?style=flat-square)](tests/run.lua)
[![Official firmware: verified](https://img.shields.io/badge/official%20firmware-verified-A273FF?style=flat-square)](docs/stories/01a2aa571e82794a-dino-sync-shipped.md)
[![Permissions: mesh + led](https://img.shields.io/badge/permissions-mesh%20%2B%20led-FFBA72?style=flat-square)](app/app.json)

**A Solana OS badge app rebuilt from one AI-labelled tweet image.**
Pick one of four animated dinosaurs, press SELECT, and every nearby badge
running the app shows the same dino. No server we own, no wallet, no sign-up.

[Two-badge playground](https://chainsona.github.io/dino-sync/play/) ·
[Single badge on the official firmware](https://chainsona.github.io/dino-sync/live/) ·
[The breakdown](https://chainsona.github.io/dino-sync/) ·
[Source](https://github.com/chainsona/dino-sync)

![Two emulated Solana OS badges synced on Egg Tumble](docs/emulator/two-badges.png)

## The short version

The source post says “one last video”, but X serves a single image marked
**Made with AI**. The image shows a fictitious **Dino Sync** app, the words
“58WENU picked dino 3”, and a mock `mesh.send` → `on_mesh` → `ui.anim` snippet.
The author's linked 32:02 tutorial demonstrates the real mesh, bridge, profile
and GIF primitives with a “friends” colour demo. There was no Dino Sync client
to scrape.

This repository supplies the missing app:

- Four 64×40 looping GIF cards, drawn at 3× on the 320×218 app area.
- Local LEFT/RIGHT preview; SELECT commits and broadcasts complete state.
- A Lamport clock plus badge-id tie-break, a 1.5 s full-state heartbeat and
  6 s peer expiry, so dropped or late packets cannot undo a newer pick.
- DOWN opens Solana OS's own `mesh.bridge()` panel for out-of-range badges.
- CANCEL exits; the selected dino, clock and winner survive relaunch.
- Only `mesh` and `led` permissions, zero HTTP hosts, zero wallet access.

The evidence, assumptions and unresolved limits are recorded in the
[reverse-engineering notes](docs/01a2aa571e827962-reverse-engineering-notes.md)
and the [protocol spec](docs/specs/01a2aa571e8275e0-dino-sync.md).

## Try the real firmware

The [playground](https://chainsona.github.io/dino-sync/play/) boots two copies
of Solana's official WebAssembly emulator, each with its own unclaimed badge
id, Wi-Fi and mesh channel 6. Its buttons call the same hardware key handlers
as the badge.

| Key | Result |
|---|---|
| LEFT / RIGHT | Preview the previous / next dino locally |
| SELECT | Commit your preview, pulse the LEDs, broadcast to the peer |
| DOWN | Open the OS bridge-code panel |
| CANCEL | Exit to the launcher; re-open to restore saved state |

The single-badge view is at `/dino-sync/live/` and is linked from the
[breakdown page](https://chainsona.github.io/dino-sync/).

## Put it on a badge

The App Store package is [`app/`](app): `main.lua`, `app.json`,
`lib/sync.lua`, and four GIFs in `art/`. It totals 105,415 bytes across seven
files.

1. Download the ZIP from [Releases](https://github.com/chainsona/dino-sync/releases/latest).
2. Open the official [App Store submit page](https://solana.com/breakpoint/badge/apps/submit).
3. Drop the folder or ZIP onto the page and use **Try in emulator**, **Run on
   badge**, or **Publish** once your linked X account is signed in.

`app/` is prepared for the official store, not submitted by this repository.
The shipped verification covers the official emulator and store compiler.

## Verification

Requirements: Lua 5.5, Python with Pillow, Node, and a local Chromium/Chrome.
`npm ci` installs `playwright-core`.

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

Measured on 2026-12-25:

| Check | Result |
|---|---|
| Lua state-machine tests | 13 passed |
| Package contract | 7 files / 105,415 bytes; four 64×40, 12-frame GIFs; only `mesh` and `led` |
| Official store compiler 5.5.1-sol.1 | `main.lua` and `lib/sync.lua` compile; the same test suite passes on the official 32-bit VM |
| Official emulator, two iframes | Distinct badge ids, mesh channel 6, preview stayed local, badge 01 moved both 1→2, badge 02 wrapped to 4, CANCEL exited, relaunch restored 4 |
| Wireless takeover reproducer | Forged HELLO + APP frames moved both badges to dino 4 at clock `2147483647`; victim SELECT wrapped to `-2147483648` |
| Heap | 63,111 bytes peak in the final two-badge run; 67,154 bytes after 23 rapid switches, against a 98,304-byte cap |
| Browser errors | 0 page errors, 0 script errors, 0 OOMs, 0 long callbacks |
| Site | Desktop 1440 + mobile 390: no overflow, images and local links resolved |

The firmware proof writes its screenshot and a claim-token-free console excerpt
to [`docs/emulator/`](docs/emulator/). The live run is in
[`tools/emulator/run.mjs`](tools/emulator/run.mjs).

## How the sync works

```lua
-- wire state, far below the 200-byte mesh limit
{ v = 1, i = 3, s = 8, b = "7K2Q9M" }
```

`i` is the dino index, `s` is a Lamport clock, and `b` is the badge that won
at that clock. Local SELECT increments `s` and sets `b` to `badge.id()`. A
receiver validates every field and adopts only when its clock is greater, or
when clocks match and the incoming winner sorts later. INVALID or stale input
does not move the screen; valid input from a new sender counts that badge as
present for six seconds.

The app heartbeats its complete state every 1.5 s and immediately on launch.
That lets a newcomer catch up and recovers from loss without reply storms.
LEFT/RIGHT never increment the clock, so holding a direction cannot flood
the four-messages-per-second mesh.

## Security

Dino Sync deliberately treats the mesh as an untrusted display channel. Mesh
frames are unauthenticated: a device that can transmit ESP-NOW action frames
on the event channel can introduce a fresh badge id and forge a winning dino
pick without a mesh key or bridge code. A forged `s = 2147483647` also exposes
a 32-bit Lamport-clock wrap in v1.0.0. The full evidence, frame layout and
Android reachability analysis are in the
[wireless takeover advisory](docs/security/01a2aa6ecd2770bc-wireless-mesh-takeover.md).

The confirmed impact is limited to Dino Sync state corruption/denial — no
wallet, account, or code execution is exposed. Stock Android cannot inject
ESP-NOW alone; a phone-operated attack needs an ESP32 companion (or a rooted,
injection-capable Wi-Fi driver).

## Project map

| Path | Purpose |
|---|---|
| [`app/main.lua`](app/main.lua) | UI, key handling, storage, heartbeat, LED pulse |
| [`app/lib/sync.lua`](app/lib/sync.lua) | Pure state machine, independently testable with stock Lua |
| [`app/art/`](app/art/) | Four animated GIF cards built from CC BY 3.0 silhouettes |
| [`tools/build_art.py`](tools/build_art.py) | Deterministic GIF scene generator |
| [`tests/run.lua`](tests/run.lua) | 13 zero-dependency convergence tests |
| [`tests/check_assets.py`](tests/check_assets.py) | Solana OS package limits and GIF metadata |
| [`tools/emulator/run.mjs`](tools/emulator/run.mjs) | Two-badge end-to-end test on the official wasm firmware |
| [`tests/site.test.mjs`](tests/site.test.mjs) | Desktop/mobile layout, image, anchor and local-link checks |
| [`site/`](site/) | Breakdown, two-badge playground and single-badge firmware view |
| [`docs/`](docs/index.md) | Spec, reverse-engineering notes, success and failure stories |
| [`art-src/icons/`](art-src/icons/) | Original CC BY 3.0 SVG silhouettes and attribution |

## Credits and license

Dino silhouettes are by Lorc and Delapouite from
[Game-icons.net](https://game-icons.net), used under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/); exact files and
changes are in [`art-src/icons/CREDITS.md`](art-src/icons/CREDITS.md). The
Solana OS emulator files are © Solana Foundation under the MIT license, kept
with their license in [`site/emulator/`](site/emulator/). The emulator
integration was informed by the public
[Met badge project](https://github.com/andrzejsantocki/met-badge).

The project's own source is source-available under the terms in
[`LICENSE`](LICENSE); third-party assets keep their own licenses.
