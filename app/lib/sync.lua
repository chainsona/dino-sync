-- Dino Sync's pure state machine. No badge globals live in this module, so the
-- convergence rules can be tested with the stock Lua interpreter.
local Sync = {}
Sync.__index = Sync

local PROTOCOL = 1

local function integer(value)
  if math.type(value) == "integer" then return value end
  return nil
end

local function nonneg(value)
  local n = integer(value)
  if n and n >= 0 then return n end
  return 0
end

local function string_or(value, fallback)
  if type(value) == "string" then return value end
  return fallback
end

function Sync.new(opts)
  opts = type(opts) == "table" and opts or {}
  local size = integer(opts.size)
  if not size or size < 1 then size = 1 end
  local index = integer(opts.index) or 1
  if index < 1 then index = 1 elseif index > size then index = size end

  return setmetatable({
    size = size,
    index = index,
    shared_index = index,
    clock = nonneg(opts.clock),
    winner = string_or(opts.winner, ""),
    me = string_or(opts.me, ""),
    peers = {},
  }, Sync)
end

function Sync:pick(delta)
  delta = integer(delta) or 0
  self.index = ((self.index - 1 + delta) % self.size) + 1
  return self.index
end

function Sync:set_me(id)
  if type(id) == "string" then self.me = id end
end

function Sync:commit(now, id)
  self:set_me(id)
  self.clock = self.clock + 1
  self.winner = self.me
  self.shared_index = self.index
  return self:message()
end

function Sync:message()
  return { v = PROTOCOL, i = self.shared_index, s = self.clock, b = self.winner }
end

-- Returns true when the message changed the visible dino or winner. Valid
-- messages always prove the sender is running the app, even when ignored.
function Sync:receive(from, msg, now)
  if type(from) ~= "string" or from == "" or from == self.me then return false end
  if type(msg) ~= "table" or msg.v ~= PROTOCOL then return false end

  local incoming = integer(msg.i)
  local seq = integer(msg.s)
  if not incoming or incoming < 1 or incoming > self.size then return false end
  if not seq or seq < 0 then return false end
  if msg.b ~= nil and type(msg.b) ~= "string" then return false end

  self.peers[from] = nonneg(now)
  local winner = msg.b or from

  local adopt = false
  if seq > self.clock then
    self.clock = seq
    adopt = true
  elseif seq == self.clock then
    if winner > self.winner or (winner == self.winner and incoming < self.shared_index) then
      adopt = true
    end
  end

  if adopt then
    self.index = incoming
    self.shared_index = incoming
    self.winner = winner
  end
  return adopt
end

function Sync:peer_count(now, ttl)
  now = nonneg(now)
  ttl = integer(ttl) or 6000
  local count = 0
  for _, seen in pairs(self.peers) do
    if now - seen < ttl then count = count + 1 end
  end
  return count
end

function Sync:prune(now, ttl)
  now = nonneg(now)
  ttl = integer(ttl) or 6000
  for id, seen in pairs(self.peers) do
    if now - seen >= ttl then self.peers[id] = nil end
  end
end

return Sync
