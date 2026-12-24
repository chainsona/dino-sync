// Runs Dino Sync on the official Solana OS firmware (WebAssembly build) and
// exposes a small API for the standalone page, the two-badge playground, and
// the headless firmware test.
const Q = new URLSearchParams(location.search);
const EMBED = Q.get("embed") === "1";
const APP_ID = "dino-sync";
const EMULATOR = "../emulator/";
const APP = "./app/";
const NAME = { up: 0, down: 1, left: 2, right: 3, select: 4, back: 5, home: 6 };
const log = [];
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

document.documentElement.classList.toggle("emu-embed", EMBED);

function out(text) {
  log.push(String(text));
  const node = document.getElementById("log");
  if (node) {
    node.textContent = log.slice(-80).join("\n");
    node.scrollTop = node.scrollHeight;
  }
}

async function inject(rel) {
  await new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = rel;
    script.onload = resolve;
    script.onerror = reject;
    document.head.append(script);
  });
}

async function waitForId(api, maxMs = 15000) {
  const start = performance.now();
  while (performance.now() - start < maxMs) {
    api.cmd("cloud");
    await sleep(350);
    const found = [...log.join("\n").matchAll(/^\s+id=([A-Za-z0-9]{6})\b/gm)];
    if (found.length) return found.at(-1)[1];
    await sleep(250);
  }
  return null;
}

async function boot() {
  await inject(EMULATOR + "solana-os.js");
  const M = await SolanaOS({
    locateFile: (file) => EMULATOR + file,
    server: "https://badge-api.solana.com",
    serverAliases: [location.origin],
    print: out,
    printErr: out,
  });

  const fn = (name, ret, args) => (...values) => M.ccall(name, ret, args, values);
  const consoleCmd = fn("emu_console", null, ["string"]);
  const fbPtr = fn("emu_framebuffer", "number", []);
  const frame = fn("emu_frame", "number", []);
  const ledsPtr = fn("emu_leds", "number", []);
  const ledVersion = fn("emu_leds_version", "number", []);
  const buttonLine = fn("emu_button_line", "number", ["number"]);
  const setButtons = fn("emu_buttons_set", null, ["number"]);
  const current = fn("emu_current_app", "string", []);

  const KEY = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
                Enter: "select", Escape: "back", h: "home" };
  let held = 0;
  const press = (name, down) => {
    const bit = buttonLine(NAME[name]);
    held = down ? held | bit : held & ~bit;
    setButtons(held);
  };
  addEventListener("keydown", (event) => {
    if (event.target.closest("input, textarea") || event.repeat || !(event.key in KEY)) return;
    event.preventDefault();
    press(KEY[event.key], true);
  });
  addEventListener("keyup", (event) => {
    if (event.key in KEY) press(KEY[event.key], false);
  });

  const canvas = document.getElementById("screen");
  const ctx = canvas.getContext("2d");
  const pixels = ctx.createImageData(320, 240);
  const leds = [...document.querySelectorAll(".led")];
  let painted = -1;
  let lastLed = -1;
  (function draw() {
    if (frame() !== painted) {
      painted = frame();
      pixels.data.set(M.HEAPU8.subarray(fbPtr(), fbPtr() + 320 * 240 * 4));
      ctx.putImageData(pixels, 0, 0);
    }
    const version = ledVersion();
    if (version !== lastLed) {
      lastLed = version;
      const colors = M.HEAPU32.subarray(ledsPtr() >> 2, (ledsPtr() >> 2) + 8);
      leds.forEach((node, i) => {
        const c = colors[i] || 0;
        node.style.background = `rgb(${(c >> 16) & 255},${(c >> 8) & 255},${c & 255})`;
      });
    }
    requestAnimationFrame(draw);
  })();

  const api = {
    ready: false,
    log,
    current,
    badgeId: null,
    cmd(command) {
      out(`> ${command}`);
      consoleCmd(command);
    },
    async tap(name, hold = 120) {
      press(name, true);
      await sleep(hold);
      press(name, false);
      await sleep(hold);
    },
    leds: () => [...M.HEAPU32.subarray(ledsPtr() >> 2, (ledsPtr() >> 2) + 8)],
    appData() {
      try {
        return JSON.parse(M.FS.readFile(`/sdcard/hh/apps/${APP_ID}/data.json`, { encoding: "utf8" }));
      } catch {
        return null;
      }
    },
  };
  window.emuApi = api;

  // Let the badge finish its splash and mount its SD card.
  await sleep(2600);
  api.cmd('wifi connect "Emulator Guest"');
  api.badgeId = await waitForId(api);

  const files = await (await fetch(APP + "files.json")).json();
  const root = `/sdcard/hh/apps/${APP_ID}`;
  for (const rel of files) {
    const bytes = new Uint8Array(await (await fetch(APP + rel)).arrayBuffer());
    // The store installs main.lua and app.json at the app root and every
    // other bundled file under files/, exactly like an installed app.
    const path = rel === "main.lua" || rel === "app.json"
      ? `${root}/${rel}`
      : `${root}/files/${rel}`;
    const dir = path.slice(0, path.lastIndexOf("/"));
    try { M.FS.mkdirTree(dir); } catch { /* already exists */ }
    M.FS.writeFile(path, bytes);
  }
  api.cmd(`lua run ${APP_ID}`);
  await sleep(900);
  api.ready = true;
  document.documentElement.classList.add("emu-ready");
}

window.emuApi = {
  ready: false,
  badgeId: null,
  async tap() {},
  cmd() {},
  log,
};

boot().catch((error) => {
  out(`DINO SYNC BOOT ERROR: ${error?.stack || error}`);
  document.documentElement.classList.add("emu-error");
  window.emuApi.error = String(error);
});
