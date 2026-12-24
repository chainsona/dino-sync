# Reverse engineering Dino Sync

## The source

[The tweet](https://x.com/HeyAndyS/status/2120597274589839454) is a single
AI-labelled image, not a video. Its mock code uses `mesh.send("*", { i = i })`,
`on_mesh`, and `ui.anim`. Solandy's linked 32:02 tutorial shows the real
Solana OS primitives through a separate “friends” demo. No Dino Sync client
was published.

## What was rebuilt

- A complete Solana OS app (`app/`): four looping GIFs, local preview,
  SELECT to broadcast, OS bridge panel, LED confirmation, persistence.
- A minimal replicated-state protocol: complete state, Lamport clock,
  badge-id tie-break, 1.5 s heartbeat, six-second peer expiry.
- A public two-badge playground running two instances of the official
  WebAssembly firmware with real unclaimed badge ids and mesh channel 6.
- A test suite, spec, evidence notes, release archive, and Pages site.

## What is approximate or intentionally different

- No artwork or likeness from the tweet is reused. The dinosaur cards use
  separately licensed CC BY 3.0 silhouettes, animated and composed here.
- The mock snippet shows only an index. The shipped message adds a version,
  clock and winner so late and simultaneous choices converge deterministically.
- The badge is 320×218; the mock illustration's screen is not used as a pixel
  reference. The card is four 64×40 GIFs drawn at 3×.
- Physical RF range, real button feel and battery use were not measured.
  Verification covers the official firmware emulator and official store
  compiler. No App Store listing was created by this repository.

## Last verification

13 Lua tests; 7-file, 105,415-byte package; official compiler 5.5.1-sol.1
passes; two official emulator instances synced 1→2 and then 2→4, persisted
across relaunch, with 63,111 bytes peak Lua heap and no errors. The switching
stress run peaked at 67,154 bytes against a 98,304-byte cap.

See [`docs/01a2aa571e827962-reverse-engineering-notes.md`](docs/01a2aa571e827962-reverse-engineering-notes.md)
for the full evidence trail and uncertainty list.
