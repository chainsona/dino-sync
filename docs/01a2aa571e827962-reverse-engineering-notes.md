---
date: 2026-12-25
---

# Reverse-engineering notes

Research was done on 2026-12-25 from Paris. Every observation below records
what was directly seen; the app design choices are marked as inference.

## The source post

- URL: [x.com/HeyAndyS/status/2120597274589839454](https://x.com/HeyAndyS/status/2120597274589839454)
- Author: Solandy (`@HeyAndyS`)
- Posted: 2026-11-11 at 20:19
- Observed text: “One last video about the @SolanaEvents hw badge, just because
  I'm so hyped about it! How badges can communicate with each other, and how
  they show such nice pictures and animations! See you here and soon in
  London!”

### What the media is

- X's media link resolves to `/photo/1`; the page exposes one `Image`, not a
  video element. `yt-dlp` reports “No video could be found in this tweet.”
- The image carries the label **Made with AI**.
- It is a promotional illustration: a smiling man holds a small badge beside a
  larger badge, with a stylised “CONNECT THE BADGES” headline, lightning, the
  title **Dino Sync**, and a mock code panel.
- Visible mock code:

  ```lua
  mesh.send("*", { i = i })

  function on_mesh(from, msg)
    i = msg.i
    ui.anim(64, 14, gifs[i])
  ```

- The mock screen reads **Dino Sync**, **“58WENU picked dino 3”**, an image of
  a purple dinosaur, and a hint strip. This is an illustration of an app, not
  an App Store listing or source code.
- A search for “Dino Sync” on X and in the public Solana badge App Store at
  research time returned no matching listing. The image's AI label and the
  absence of a listing are why this project is a rebuild from the idea rather
  than a clone of an existing client.

## The tutorial reply

Solandy's reply links to
[`youtube.com/watch?v=eq0bYNEQZ7E`](https://www.youtube.com/watch?v=eq0bYNEQZ7E):
**Badge to Badge Communication [Solana Badge Tutorial] - Nov 9th '26**.

- Upload date reported by YouTube: 2026-11-11
- Duration: 1,922 seconds (32:02)
- Description: “How Solana hardware badges can communicate with each other...”
  and a link to the official Lua API `#mesh-permission-mesh`.
- Chapters read from the description: introduction; changes in Solana OS
  (0.5.12 in the video); profile permission; reading badge profiles; mesh;
  bridging badges; messages through mesh; writing an app; conclusion; images
  on the badge.
- The demo builds an app called “friends” to print profile data, list nearby
  badges, send `{ hello = true }`, and use colors and GIF frames as a demo. It
  is not the Dino Sync app.
- The tutorial shows `mesh.nearby`, `mesh.send`, `on_mesh`, `mesh.bridge`,
  `mesh.bridge()`'s code screen, and `ui.anim` switching GIFs. It calls out the
  same important constraint found in the docs: both badges must be running the
  same app for mesh messages to arrive.

## The governing API facts

Read from the [Solana OS Lua API](https://solana.com/breakpoint/badge/apps/docs)
and the public
[`solana-foundation/solana-os`](https://github.com/solana-foundation/solana-os)
tree:

- `ui.anim` exists from Solana OS 0.5.9. Later builds can also show PNGs,
  pixel art, and canvas art.
- `mesh.send(to, msg)` accepts `"*"` or a badge id and a table of at most 200
  bytes as JSON. The mesh allows at most four messages per second.
- `on_mesh(from, msg)` only receives messages from the same app on badges that
  are nearby or bridged.
- `mesh.bridge()` shows a bridge code. Bridging gives the same nearby/send
  API through the server and works without shared radio range.
- Both Wi-Fi and mesh use the badge's one radio. Opening a mesh app takes the
  radio from Wi-Fi on older builds; newer builds can stay online on the mesh
  channel.
- Installed app layout is `main.lua` and `app.json` at the app root, with
  other bundled files under `files/`.
- The official emulator runs the firmware's own C code as WebAssembly. Two
  tabs on one origin are two emulated radios via `BroadcastChannel`; `?badge=2`
  gives the second tab its own MAC and NVS namespace.
- Emulator device routes call `https://badge-api.solana.com`; that server
  returned an `access-control-allow-origin: *` preflight. The test therefore
  gets real unclaimed badge ids and mesh channel 6.

## What had to be inferred

The post and tutorial do not specify a robust protocol. These are decisions in
this implementation:

- **Preview is local.** LEFT/RIGHT changes only the screen. SELECT increments
  a Lamport clock and broadcasts complete state.
- **Complete state, not commands.** `{ v = 1, i = index, s = clock, b = badge }`.
  The receiver validates each field and compares `(clock, winner)`; an equal
  clock is broken by a stable badge-id ordering.
- **Every badge heartbeats every 1.5 seconds.** Valid messages prove the sender
  is running the app, so the app counts unique senders and expires them after
  6 seconds without a message.
- **Four small animations are preloaded.** This avoids recreating an allocation
  on every menu move and keeps the measured heap far below the 96 KB cap of
  older builds.
- **Only `mesh` and `led` are requested.** No X profile, wallet, server, HTTP
  host, analytics, or purchase permissions are needed for the concept.

## Evidence not available

- No physical Breakpoint 2026 badge was attached to this machine, so RF range,
  real button feel, LED brightness, and battery were not measured.
- The App Store listing was checked at research time, not exhaustively
  monitored afterwards.
- No source code for the illustrated Dino Sync app was found in the tweet,
  the tutorial description, or a public repository search.

## Sources

| Source | What it established |
|---|---|
| [Tweet](https://x.com/HeyAndyS/status/2120597274589839454) | Text, date, image, code visible in the image, AI label |
| [Tutorial](https://www.youtube.com/watch?v=eq0bYNEQZ7E) | Actual APIs used and demonstrated live |
| [Lua API](https://solana.com/breakpoint/badge/apps/docs) | Published limits, lifecycle, image, mesh and profile contracts |
| [Solana OS source](https://github.com/solana-foundation/solana-os) | Emulator implementation and install layout |
| [App Store](https://solana.com/breakpoint/badge/apps) | Search for a pre-existing Dino Sync listing |
| [Met](https://github.com/andrzejsantocki/met-badge) | A public badge-app example showing how to vendor the official wasm emulator and bootstrap two tabs |
