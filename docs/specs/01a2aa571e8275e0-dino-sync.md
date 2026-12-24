---
date: 2026-12-25
---

# Dino Sync: badge-to-badge animation sharing

## Problem

The tweet at
[`x.com/HeyAndyS/status/2120597274589839454`](https://x.com/HeyAndyS/status/2120597274589839454)
shows a concept called **Dino Sync**: two Solana Breakpoint 2026 badges show
the same animated dinosaur after one badge sends `mesh.send("*", { i = i })`
and the other runs `on_mesh` and replaces `ui.anim(64, 14, gifs[i])`.

The attached image is marked **Made with AI** and is a concept illustration,
not a shipped App Store app. The author's
[full tutorial](https://www.youtube.com/watch?v=eq0bYNEQZ7E) explains the
primitives used in the illustration. This project turns that concept into a
real, inspectable Solana OS app.

## Goal

Let people at a conference point one badge at another and make the same
animated dinosaur appear on both screens with no server, pairing flow, or
internet connection. The app must also work across a Solana OS bridge when a
badge is out of radio range, and through the official emulator.

## Non-goals

- Reproducing the illustrated person, the AI-generated artwork, or the tweet's
  layout.
- Collecting names, X handles, wallet addresses, or analytics.
- A permanent cloud leaderboard or a token.
- Sending on every directional-key repeat; the mesh is capped at four messages
  per second and a preview is not a commitment.

## What is verified

- The tweet's attached media is a single AI-labelled image. X's media link is
  `/photo/1` and `yt-dlp` reports no video in the status.
- The author's tutorial, published 2026-11-11, demonstrates `profile.me`,
  `profile.get`, `mesh.nearby`, `mesh.send`, `mesh.bridge`, `on_mesh`, and
  `ui.anim`. It uses a "friends" demo, not a shipped Dino Sync app.
- The official Solana OS API documentation specifies the `mesh` and `led`
  permissions, a 200-byte JSON message limit, four mesh messages per second,
  and `ui.anim` support from Solana OS 0.5.9.
- Solana's official emulator supports two tabs with `?badge=2` and a
  BroadcastChannel radio. Device routes are served by
  `https://badge-api.solana.com`.

## Behaviour

1. On launch, the badge shows the art and name for its saved dino, numbered
   1–4. With no saved state it starts on Rex Roar.
2. LEFT and RIGHT move the local preview through the four dinos. They do not
   broadcast, so holding a directional key cannot flood the mesh.
3. SELECT increments a Lamport clock, records the badge id as the winner and
   broadcasts the complete state `{ v = 1, i = n, s = clock, b = badge }`.
   A short LED pulse confirms the send.
4. Badges running Dino Sync receive that table in `on_mesh`. They validate it,
   adopt it when `(clock, winner)` is newer than their own state, save it,
   switch the visible preloaded animation and pulse their LEDs.
5. Every 1.5 seconds each badge broadcasts its current complete state as a
   heartbeat. This lets a newcomer catch up and heals dropped packets without
   a reply storm. Peers are counted only after a valid Dino Sync message and
   expire after 6 seconds of silence.
6. DOWN calls `mesh.bridge()`, opening Solana OS's bridge-code UI. The firmware
   handles the radio/server transport; the app continues to use the same
   complete-state messages on both ends.
7. CANCEL exits without intercepting BACK. HOME is the OS's.
8. State survives relaunch through `storage` as the selected index, clock and
   winner. Corrupt or out-of-range saved values fall back safely.

## State and convergence

The app keeps `index`, `clock`, `winner`, and `me`. Local SELECT does
`clock = clock + 1` and chooses `winner = me`. A valid incoming message first
advances the local clock to `max(clock, incoming clock)`, so the next local
choice still outranks what it just heard. If the incoming clock is greater,
or clocks tie and its winner sorts later, the receiver adopts its index.

The sender retransmits complete state, not an instruction. A lost message is
healed by the next heartbeat; a late duplicate cannot undo a newer choice
because its clock is older.

## Diagram: two badges, one shared screen

![Two badge sync sequence](./diagrams/01a2aa571e8275e0/sync-flow.svg)

This diagram shows the path from a local preview to a converged shared
animation, both over the radio and through a bridge. Read it when changing
the message contract, the comparison rule, or the heartbeat.

- Participants: Badge A is the sender; Badge B runs the same app; the radio is
  ESP-NOW at the event's mesh channel; the bridge is Solana OS's optional
  server relay when the badges are out of range.
- Sequence: preview only → SELECT commits and broadcasts complete state →
  receiver validates and compares → both heartbeat the complete state.
- Failure paths: invalid tables are ignored; missing packets are repeated by
  the 1.5-second heartbeat; peers expire after 6 seconds without a valid
  message; a restarted badge catches up from the next heartbeat.
- References: [main.lua](../../app/main.lua),
  [sync.lua](../../app/lib/sync.lua),
  [official Lua API](https://solana.com/breakpoint/badge/apps/docs),
  [tutorial](https://www.youtube.com/watch?v=eq0bYNEQZ7E).

## Message contract

| Field | Type | Meaning |
|---|---|---|
| `v` | integer | Protocol version, currently `1`. Other values are ignored. |
| `i` | integer | Dino index from 1 to 4. |
| `s` | integer | Lamport clock, non-negative. |
| `b` | string | Badge id of the sender that won at `s`; used as a stable tie-break. |

The table is encoded by Solana OS as JSON and stays far below the 200-byte
limit. Only `mesh` and `led` permissions are requested; there are no hosts.

## Screen

- 320×218 app area, theme-aware background.
- Header: `DINO SYNC` and a live `<n> LINKED` count.
- Centre: four 64×40 GIFs are loaded once at startup and drawn at 3× (a
  192×120 card) from x=64, y=26. Preloading avoids allocating a fresh decoder
  and frame buffer on every directional key, which otherwise pushed a later
  switch close to the 96 KB Lua heap cap on older firmware.
- Below: `1/4 · REX ROAR`-style current dino label and a single event line.
- Bottom: key hint.
- On Solana OS before 0.5.9, where `ui.anim` is unavailable, show an upgrade
  message and accept CANCEL instead of failing at runtime.

## Acceptance criteria

- Four bundled, looping GIFs exist and all are below the app package limits.
- LEFT/RIGHT wrap through 1–4, SELECT broadcasts exactly one message, DOWN
  calls `mesh.bridge()`, CANCEL returns false, and old state loads safely.
- Two official emulator badges, both Wi-Fi-on and running the app, converge on
  the same animation after SELECT on either side.
- The public site lets a visitor press the six hardware keys on two visible
  emulated badges and watch the sync happen in the real firmware.
- Unit tests, asset checks, the official firmware browser run, and the live
  URL all pass before the release is reported.

## Test plan

- Lua unit tests for initialisation, wrapping, clocks, tie-break, malformed
  messages, peer expiry, and the message size.
- Python checks for manifest fields, package file rules, GIF dimensions,
  animation frame counts, and total size.
- Headless Chromium run against the official Solana OS wasm: install the app,
  join emulator Wi-Fi, open two badges, press the hardware buttons and assert
  both screens change and `lua mem` shows no errors.
- A live smoke test against the deployed GitHub Pages URL.

## Limitations

- The mesh is a shared broadcast medium. Messages are unauthenticated, so the
  app treats them as display-only state and never sends anything secret.
- Discovery is by app-specific valid message, not a guarantee that every badge
  in the room is running this app.
- A connected bridge survives range and tunnel restrictions only when Wi-Fi
  and the Solana OS server are available.
- Real-badge RF range, battery, and hardware button feel remain unmeasured;
  verification covers the official firmware emulator and unit harness.
