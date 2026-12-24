---
date: 2026-12-25
---

# Wireless mesh takeover and 32-bit clock wrap

## Verdict

Two issues are confirmed in Dino Sync v1.0.0:

1. **Unauthenticated wireless state takeover** — an arbitrary ESP-NOW
   transmitter on the event mesh channel can introduce a fresh badge id and
   drive every nearby Dino Sync badge to any dino. It does not need a badge,
   wallet, account, mesh key, or pairing code. This is an application-level
   integrity and availability failure, not device compromise. CWE-345.
2. **32-bit Lamport-clock wraparound** — a forged `s = 2147483647` makes the
   victim's next SELECT wrap to `-2147483648`. Peers reject the negative
   clock; a peer heartbeat can restore the attacker's state again. CWE-190.

There is **no phone-only stock-Android exploit** for the app as built. The
wireless primitive is ESP-NOW, which stock Android does not speak. The exploit
becomes phone-operated with a small ESP32 ESP-NOW companion (controlled by the
phone over BLE or Wi-Fi), or possibly with a rooted, injection-capable Wi-Fi
driver; the latter was not tested. Dino Sync registers no BLE service or
Wi-Fi listener, so a stock phone has no direct radio endpoint.

## 1. Forged mesh state

### Preconditions

- A device able to transmit ESP-NOW vendor action frames on the event mesh
  channel. The public badge API config reported channel 6 when checked
  (`https://badge-api.solana.com/api/config`); the firmware learns the channel
  from the server.
- Knowledge that the target app id is `dino-sync`. The app id is public.
- No valid badge id, mesh key, or bridge code.

### Why it works

The official Solana OS mesh framing checks structure, source id characters,
fragment sizes, message counters, and (for a known id) that the MAC has not
changed. A fresh id is created by an ordinary HELLO and bound to the sender's
MAC. The firmware's `deliver()` and `dispatch()` do not verify a per-frame tag
for APP messages. The official API itself labels mesh messages unsigned and
recommends `mesh.meet` or a server for anything worth cheating at.

Dino Sync then trusts that APP payload as its shared display state. Its
Lamport-clock rule correctly resolves honest races, but it cannot distinguish
an honest badge from a forged mesh sender.

### Frame proof

The reproducer sends the same frame format used by the public Lua API docs
(`docs/MESH.md`, MESH framing):

| Bytes | Value |
|---|---|
| 0–1 | `48 47` (`HG`) |
| 2 | protocol version `01` |
| 3 | type `01` HELLO, then `06` APP |
| 4–9 | six-character source id, e.g. `ANDR01` |
| 10–11 | little-endian message counter, unique per source |
| 12 | fragment index `00` |
| 13 | fragment count `01` |
| 14–15 | little-endian payload length |
| 16… | UTF-8 JSON payload |

The attacker first broadcasts a 16-byte header plus:

```json
{"k":"b","n":"ANDROID","lv":0}
```

Then, 120 ms later, the APP payload:

```json
{"app":"dino-sync","to":"*","d":{"v":1,"i":4,"s":2147483647,"b":"ANDR01"}}
```

Both packets are 802.11 broadcast traffic to `ff:ff:ff:ff:ff:ff`, encrypted
false, on channel 6. An ESP32 registers the broadcast peer, sets channel 6,
and builds these frames. Dino Sync's `on_mesh` receives the inner `d` table;
`2147483647` is a valid 32-bit integer. The Lamport comparison accepts it because
it is greater than any current clock, and both badges switch to dino 4.

### Reproduced output

`npm run build && npm run test:security` prints:

```text
boot: <two real emulator ids>, mesh channel 6
takeover: both badges accepted forged state, clock 2147483647, winner ANDR01, dino 4
wrap: badge 01 SELECT produced clock -2147483648 (32-bit integer overflow)
lock: badge 02 relaunch sends 2147483647 and the victim adopts the forged dino again
PASS wireless mesh takeover (emulator radio boundary)
```

The test injects at the official firmware's virtual radio boundary, after
which the firmware uses its own mesh framing and APP delivery code. It does
not touch real radios. The ESP32 variant is the same bytes on the air, but has
not been hardware-tested here.

## 2. Lamport wrap

`app/lib/sync.lua` accepts any non-negative Lua integer for `s`. On the
badge's 32-bit Lua VM, a forged `s = 2147483647` is legal and wins. The next
local `commit()` does `clock + 1`, which wraps to `-2147483648`. Peers reject
that negative clock (`seq < 0`), so the victim's own choice cannot be adopted.
Until another non-negative message arrives, its local clock is negative;
another badge's heartbeat restores the attacker's value if it is still built
on that forged state. Restarting the app resets a negative saved clock to
zero, but that only starts a new temporary race and does not remove the
takeover primitive.

The same 32-bit overflow was reproduced with the official
`5.5.1-sol.1` store compiler's Lua VM, independent of the browser emulator.

## What a stock Android phone can actually do

| Path | Result |
|---|---|
| Dino Sync over Bluetooth LE | No. The manifest asks only for `mesh` and `led`; Bluetooth stays off unless an app calls `ble.on()`. |
| Android Wi-Fi to Dino Sync | No. The app has no TCP/HTTP listener and no `http` permission. |
| Android WebSocket / REST to the badge | No. No app server or host permission exists. |
| Official bridge | Needs the target badge to display a short-lived signed bridge code. An Android emulator cannot bridge without that code. |
| Raw ESP-NOW from stock Android | No. Android does not expose ESP-NOW; it is an ESP32 vendor feature. |
| Android + ESP32 ESP-NOW companion | Yes, in principle: the phone sends a command over BLE or Wi-Fi to an ESP32, which transmits the two frames. |
| Rooted Android with monitor/injection | Possible only on supported Wi-Fi firmware; untested. |

If Dino Sync is ever given a BLE phone interface, the same no-pairing,
no-encryption rule applies to Solana OS BLE. A nearby Android could connect to
an unprotected writable characteristic and change the dino. That would be a
new phone-only wireless path, not an exploit in v1.0.0.

## What is not exploitable here

- Incoming table fields are validated: protocol version, integer types,
  index 1..4, non-negative clock, string winner.
- Message input cannot execute Lua, HTML, or JavaScript. The screen renders a
  fixed GIF selected by a bounded index; the website uses textContent.
- No key material, wallet, purchase, or account permission is exposed to the
  mesh or the app. A mesh spoof cannot move funds or install code.
- The web playground's cross-origin frames are same-origin with their parent
  and accept no untrusted HTML; the host's console output uses textContent.

The confirmed impact is therefore dishonest/corrupted Dino Sync state and
denial of the victim's own SELECT until recovery, not remote code execution.

## Fix guidance

- For integrity, authenticate state or fall back to signed
  `mesh.meet`/server confirmation. A client-side ordering fix cannot make an
  unauthenticated broadcast authoritative.
- Reject implausible clock jumps and clamp/saturate near `2^31-1`; this
  prevents the wrap and raises the cost of poisoning, but does not stop a
  malicious sender from claiming slightly higher clocks.
- Rate-limit incoming state changes and debounce storage writes so a peer
  cannot force repeated screen churn and SD writes at the mesh rate limit.
- Treat Dino Sync as a display toy: it intentionally accepts unauthenticated
  mesh state. Do not add wallets, rewards, or access decisions to this
  protocol.

## Reproducer and sources

- Local reproducer: `tools/security/forge_mesh.mjs`
- Official mesh source:
  `https://github.com/solana-foundation/solana-os/blob/main/main/core/os_mesh.c`
- Official Lua mesh bridge:
  `https://github.com/solana-foundation/solana-os/blob/main/main/lua/lua_net.c`
- Mesh API and security notes:
  `https://solana.com/breakpoint/badge/apps/docs#mesh-permission-mesh`
- Connectivity trust notes:
  `https://solana.com/breakpoint/badge/apps/docs/connectivity#trust`
