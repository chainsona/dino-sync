-- Dino Sync: pick an animation, then broadcast its complete state to every
-- nearby badge running the same app. Radio, bridging and emulator transport
-- all belong to Solana OS; this app only ever sees mesh.send and on_mesh.
local Sync = require("lib.sync")

local GIFS = { "art/rex.gif", "art/ptero.gif", "art/plesio.gif", "art/egg.gif" }
local NAMES = { "Rex Roar", "Ptero Glide", "Plesio Drift", "Egg Tumble" }
local ACCENTS = {
  { 255, 184, 76 },
  { 20, 183, 178 },
  { 99, 89, 251 },
  { 255, 83, 94 },
}

local PEER_TTL = 6000
local HEARTBEAT_MS = 1500

-- ui.anim arrived in Solana OS 0.5.9. A store install is already newer, but
-- a copy sent over the serial console can still land on an older badge.
if not ui.anim then
  ui.bg("bg")
  ui.label(16, 58, "Dino Sync needs Solana OS 0.5.9 or newer.", { size = 14, w = 288, align = "center" })
  ui.label(16, 84, "Update from the badge's Software update screen.", { size = 12, w = 288, align = "center", color = "dim" })
  ui.hint("CANCEL exit")
  return
end

local saved = storage.get("state")
if type(saved) ~= "table" then saved = {} end

local sync = Sync.new({
  size = #GIFS,
  index = saved.index,
  clock = saved.clock,
  winner = saved.winner,
  me = badge.id() or "",
})

local anims = {}
local pulse_until = nil

ui.bg("bg")
local title = ui.label(10, 5, "DINO SYNC", { size = 14, mono = true })
local status = ui.label(180, 5, "0 LINKED", { size = 12, w = 130, align = "right", color = "dim" })
ui.rect(10, 22, 300, 1, { color = "border" })
local dino_name = ui.label(0, 158, "", { size = 20, w = ui.W, align = "center" })
local event = ui.label(10, 182, "", { size = 12, w = 300, align = "center", color = "dim" })
ui.hint("LEFT/RIGHT pick  SELECT sync  DOWN bridge")

-- Keep all four small GIFs resident. Creating and dropping a ui.anim on every
-- switch leaves large decoders waiting for the collector; four 64x40 frames
-- cost less than one churned 192x128 frame and keep memory flat.
for i = 1, #GIFS do
  anims[i] = ui.anim(64, 26, GIFS[i], { scale = 3 })
  anims[i]:show(false)
  anims[i]:stop()
end

local function save_state()
  storage.set("state", {
    index = sync.shared_index,
    clock = sync.clock,
    winner = sync.winner,
  })
end

local function pulse()
  local c = ACCENTS[sync.index]
  led.fill(c[1], c[2], c[3])
  pulse_until = sys.millis() + 140
end

local function show_dino(note)
  for i, a in ipairs(anims) do
    if i == sync.index then
      a:show(true)
      if not a:playing() then a:play() end
    else
      a:show(false)
      a:stop()
    end
  end
  dino_name:text(string.format("%d/%d  %s", sync.index, #GIFS, NAMES[sync.index]))
  if note then event:text(note) end
end

local function refresh_status()
  local now = sys.millis()
  sync:prune(now, PEER_TTL)
  local peers = sync:peer_count(now, PEER_TTL)
  if peers == 0 then
    status:text("0 LINKED")
    status:color("dim")
  else
    status:text(string.format("%d LINKED", peers))
    status:color("green")
  end
end

local function heartbeat()
  local id = badge.id()
  if id and id ~= "" then
    sync:set_me(id)
    mesh.send("*", sync:message())
  end
  refresh_status()
end

local function broadcast_selection()
  local msg = sync:commit(sys.millis(), badge.id())
  save_state()
  local ok, why = mesh.send("*", msg)
  if ok then
    show_dino("SENT  LISTENING FOR BADGES")
    pulse()
  else
    show_dino("NOT SENT  " .. tostring(why or "offline"))
  end
  refresh_status()
end

show_dino("READY  PICK A DINO")
save_state()
refresh_status()

function on_key(key)
  if key == "left" then
    sync:pick(-1)
    show_dino("PREVIEW  SELECT TO SYNC")
    return true
  elseif key == "right" then
    sync:pick(1)
    show_dino("PREVIEW  SELECT TO SYNC")
    return true
  elseif key == "select" then
    broadcast_selection()
    return true
  elseif key == "down" then
    if type(mesh.bridge) == "function" then
      mesh.bridge()
    else
      ui.toast("Bridge needs a newer Solana OS")
    end
    return true
  end
  return false
end

function on_mesh(from, msg)
  local adopted = sync:receive(from, msg, sys.millis())
  refresh_status()
  if adopted then
    save_state()
    show_dino(tostring(from) .. " picked dino " .. sync.index)
    pulse()
  end
end

function on_tick()
  if pulse_until and sys.millis() >= pulse_until then
    pulse_until = nil
    led.off()
  end
end

function on_exit()
  save_state()
end

timer.every(1000, refresh_status)
timer.every(HEARTBEAT_MS, heartbeat)
timer.after(250, heartbeat)
