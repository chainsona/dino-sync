-- Zero-dependency Lua 5.5 tests for Dino Sync's pure state machine.
--   lua tests/run.lua
local root = arg and arg[0] and arg[0]:match("^(.*)[/\\]tests[/\\]run%.lua$") or "."
package.path = root .. "/?.lua;" .. root .. "/app/?.lua;" .. package.path

local Sync = require("lib.sync")
local json = require("tests.json")

local passed, failed = 0, 0
local function check(condition, message)
  if not condition then error(message or "assertion failed", 2) end
end

local function equal(actual, expected, message)
  if actual ~= expected then
    error((message or "values differ") .. ": expected " .. tostring(expected)
      .. ", got " .. tostring(actual), 2)
  end
end

local function test(name, fn)
  local ok, err = xpcall(fn, debug.traceback)
  if ok then
    passed = passed + 1
    print("ok   " .. name)
  else
    failed = failed + 1
    print("FAIL " .. name .. "\n" .. tostring(err))
  end
end

local function fresh(overrides)
  local opts = { size = 4, index = 1, clock = 0, winner = "", me = "BADGE1" }
  for k, v in pairs(overrides or {}) do opts[k] = v end
  return Sync.new(opts)
end

test("loads saved state and clamps hostile values", function()
  local s = fresh({ index = 99, clock = -8, winner = 123, me = false })
  equal(s.index, 4, "index clamps to the last dino")
  equal(s.clock, 0, "negative clock becomes zero")
  equal(s.winner, "", "non-string winner is discarded")
  equal(s.me, "", "non-string identity is discarded")
  local tiny = fresh({ index = 0, clock = 2.5 })
  equal(tiny.index, 1, "zero index becomes one")
  equal(tiny.clock, 0, "fractional clock becomes zero")
end)

test("LEFT and RIGHT wrap through the four dinos", function()
  local s = fresh({ index = 1 })
  equal(s:pick(-1), 4, "left from one wraps to four")
  equal(s:pick(1), 1, "right wraps forward")
  equal(s:pick(3), 4, "multiple steps work")
  equal(s.index, 4, "pick updates the preview")
  equal(s.clock, 0, "preview does not claim a new clock")
end)

test("SELECT commits and broadcasts complete state", function()
  local s = fresh({ index = 2, clock = 7, winner = "OLD" })
  s:pick(2)
  equal(s.shared_index, 2, "a preview is not the shared dino")
  s:commit(1234, "NEW1")
  equal(s.index, 4, "preview becomes the shared dino")
  equal(s.shared_index, 4, "commit publishes the preview")
  equal(s.clock, 8, "commit increments the Lamport clock")
  equal(s.winner, "NEW1", "commit records the sender as winner")
  local msg = s:message()
  equal(msg.v, 1, "protocol version")
  equal(msg.i, 4, "dino index")
  equal(msg.s, 8, "clock")
  equal(msg.b, "NEW1", "winner")
  check(#json.encode(msg) <= 200, "message stays below the mesh byte limit")
end)

test("a newer clock wins and saves received state", function()
  local s = fresh({ index = 1, clock = 2, winner = "AAA111" })
  local adopted = s:receive("BBB222", { v = 1, i = 3, s = 9, b = "AAA111" }, 1000)
  equal(adopted, true, "newer clock adopted")
  equal(s.index, 3, "new dino adopted")
  equal(s.shared_index, 3, "received preview becomes the shared dino")
  equal(s.clock, 9, "clock advanced")
  equal(s.winner, "AAA111", "remote winner kept")
  equal(s:peer_count(1000, 6000), 1, "valid sender counted")
end)

test("a tied clock uses the winner id as a deterministic tie-break", function()
  local s = fresh({ index = 1, clock = 5, winner = "AAA111" })
  local low = s:receive("BBB222", { v = 1, i = 3, s = 5, b = "BBB222" }, 1000)
  equal(low, true, "lexically later winner is adopted")
  equal(s.index, 3, "winning dino applied")
  equal(s.clock, 5, "clock unchanged on a tie")
  local high = s:receive("CCC333", { v = 1, i = 2, s = 5, b = "AAA111" }, 1100)
  equal(high, false, "lower winner is ignored")
  equal(s.index, 3, "ignored message leaves dino alone")
  equal(s:peer_count(1100, 6000), 2, "valid ignored peers still count as present")
end)

test("older and malformed messages never move the dino", function()
  local s = fresh({ index = 2, clock = 9, winner = "ZZZ999" })
  equal(s:receive("BBB222", { v = 1, i = 4, s = 8, b = "AAA111" }, 1000), false, "older state")
  equal(s.index, 2, "index unchanged")
  local bad = {
    { v = 0, i = 4, s = 99, b = "A" },
    { v = 1, i = 0, s = 99, b = "A" },
    { v = 1, i = 5, s = 99, b = "A" },
    { v = 1, i = 2.5, s = 99, b = "A" },
    { v = 1, i = 3, s = -1, b = "A" },
    { v = 1, i = 3, s = 10.5, b = "A" },
    { v = 1, i = 3, s = 99, b = 42 },
  }
  for _, msg in ipairs(bad) do
    equal(s:receive("BBB222", msg, 1000), false, "malformed message ignored")
  end
  equal(s:receive("BBB222", "not a table", 1000), false, "non-table ignored")
  equal(s:peer_count(1000, 6000), 1, "only the earlier valid sender is a peer")
  equal(s.clock, 9, "invalid input cannot advance the clock")
  equal(s.index, 2, "invalid input cannot change the index")
end)

test("a local SELECT after hearing a peer still outranks it", function()
  local s = fresh({ index = 1, clock = 1, winner = "AAA111", me = "MINE01" })
  s:receive("BBB222", { v = 1, i = 3, s = 20, b = "BBB222" }, 1000)
  s:pick(-1)
  s:commit(1100)
  equal(s.clock, 21, "new local choice follows Lamport receive rule")
  equal(s.winner, "MINE01", "local badge now wins")
  equal(s.index, 2, "new preview is shared")
end)

test("a missing winner falls back to the sending badge", function()
  local s = fresh({ index = 1, clock = 0, winner = "" })
  equal(s:receive("BBB222", { v = 1, i = 3, s = 1 }, 1000), true, "uses from as winner")
  equal(s.winner, "BBB222", "fallback winner stored")
end)

test("own echoes are ignored, including for presence", function()
  local s = fresh({ index = 1, clock = 0, winner = "", me = "BADGE1" })
  equal(s:receive("BADGE1", { v = 1, i = 2, s = 10, b = "BADGE1" }, 1000), false, "self echo")
  equal(s.clock, 0, "self echo cannot advance clock")
  equal(s:peer_count(1000, 6000), 0, "self is not a peer")
end)

test("peers expire after six seconds without a valid message", function()
  local s = fresh()
  s:receive("BBB222", { v = 1, i = 1, s = 0, b = "" }, 1000)
  s:receive("CCC333", { v = 1, i = 1, s = 0, b = "" }, 5000)
  equal(s:peer_count(6000, 6000), 2, "both peers alive within the window")
  equal(s:peer_count(7000, 6000), 1, "first peer expires")
  s:prune(7000, 6000)
  equal(s:peer_count(7000, 6000), 1, "prune removes only expired peers")
  equal(s:peer_count(11000, 6000), 0, "last peer expires")
end)

test("snapshots are independent copies", function()
  local s = fresh({ index = 2, clock = 3, winner = "AAA111" })
  local msg = s:message()
  msg.i = 4
  msg.s = 999
  equal(s.index, 2, "mutating a snapshot cannot mutate app state")
  equal(s.clock, 3, "clock remains local")
end)

test("abandoning a preview leaves the committed dino untouched", function()
  local s = fresh({ index = 2, clock = 4, winner = "AAA111" })
  s:pick(1)
  equal(s.index, 3, "preview moved")
  equal(s.shared_index, 2, "shared state did not")
  equal(s:message().i, 2, "heartbeat keeps advertising the shared dino")
  s:pick(-1)
  equal(s.shared_index, 2, "moving back still leaves the commit alone")
end)

test("a same-clock heartbeat does not clobber a local preview", function()
  local s = fresh({ index = 2, clock = 4, winner = "AAA111" })
  s:pick(1)
  equal(s.index, 3, "the local preview is showing")
  equal(s:receive("BBB222", { v = 1, i = 2, s = 4, b = "AAA111" }, 5000), false,
    "the same shared state is not newer")
  equal(s.index, 3, "preview survives a stale heartbeat")
  equal(s.shared_index, 2, "shared state still did not move")
  local commit = s:commit(5100)
  equal(commit.i, 3, "SELECT publishes the surviving preview")
  equal(commit.s, 5, "local commit outranks the heartbeat")
end)

print(string.format("\n%d passed, %d failed", passed, failed))
if failed > 0 then os.exit(1) end
