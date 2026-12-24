---
date: 2026-12-25
type: failure
status: validated
related_specs:
  - ../specs/01a2aa571e8275e0-dino-sync.md
evidence_links:
  - ../../tests/run.lua
  - ../../app/lib/sync.lua
  - ../../tools/emulator/run.mjs
---

# Failure story: a heartbeat erased a preview

## Summary and impact

The first two-badge firmware test waited 1.8 seconds after pressing RIGHT on
badge 01, then pressed SELECT. The sync assertion timed out. The other badge's
heartbeat had silently reset the preview from dino 2 back to dino 1, so SELECT
correctly broadcast the old dino. A single user could not reproduce it by
pressing quickly, which made it easy to miss in inspection.

## Timeline

1. The preview passed and the shared state stayed unchanged.
2. The next test step timed out waiting for dino 2 and clock 1 on badge 02.
3. The state machine showed that a valid same-clock, same-winner message
   compared `incoming < self.index` instead of the replicated `shared_index`.
   `index` held the uncommitted preview, so the comparison wrongly treated the
   old shared value as newer.
4. The tie-break was changed to compare against `shared_index`; a regression
   test waiting beyond heartbeat was added; the two-badge test then passed.

## Root cause

The convergence function mixed a UI preview with the replicated state. A tie
should mean “same shared state unless the shared values truly differ”, never
“compare against whatever the user is currently previewing”.

## Lessons and prevention

- Keep uncommitted UI state separate from the value that is serialized,
  compared and sent.
- Add a test that waits longer than a heartbeat between receiving state and
  committing a local choice.
- In the firmware test, assert the stored shared state, not only screen
  pixels, so a silent rollback is visible.

## Follow-up validation

The regression test “a same-clock heartbeat does not clobber a local preview”
passes. The firmware test now pauses 1.8 seconds after RIGHT before SELECT
and still converges.
