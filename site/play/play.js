const KEY = {
  ArrowLeft: "left",
  ArrowRight: "right",
  ArrowDown: "down",
  ArrowUp: "up",
  Enter: "select",
  Escape: "back",
};

const cards = [...document.querySelectorAll(".badge")];
const readout = document.getElementById("readout");
const readoutLine = document.querySelector(".readout");
let active = 0;
const queues = [Promise.resolve(), Promise.resolve()];

const frameFor = (card) => card.querySelector("iframe");
const apiFor = (card) => {
  try { return frameFor(card).contentWindow.emuApi; } catch { return null; }
};

function pickActive(index) {
  active = index;
  cards.forEach((card, i) => card.classList.toggle("is-active", i === index));
}

function press(index, key) {
  const api = apiFor(cards[index]);
  if (!api || !api.ready) return;
  queues[index] = queues[index].then(() => api.tap(key)).catch(() => {});
  const button = cards[index].querySelector(`[data-key="${key}"]`);
  if (button) {
    button.classList.add("is-pressed");
    setTimeout(() => button.classList.remove("is-pressed"), 130);
  }
}

cards.forEach((card, index) => {
  card.addEventListener("pointerdown", () => pickActive(index));
  card.addEventListener("focusin", () => pickActive(index));
  card.querySelectorAll("[data-key]").forEach((button) => {
    button.addEventListener("click", () => {
      pickActive(index);
      press(index, button.dataset.key);
    });
  });
});

addEventListener("keydown", (event) => {
  if (event.repeat || !(event.key in KEY)) return;
  if (event.target.closest("a, input, textarea")) return;
  if (event.key === "Enter" && event.target.closest("button")) return;
  event.preventDefault();
  press(active, KEY[event.key]);
});

let announced = false;
setInterval(() => {
  let ready = 0;
  const states = cards.map((card) => {
    const api = apiFor(card);
    const node = card.querySelector("[data-state]");
    if (!api) { node.textContent = "WAKING…"; return false; }
    if (api.error) {
      node.textContent = "ERROR";
      node.classList.add("is-error");
      return false;
    }
    if (!api.ready) { node.textContent = "WAKING…"; return false; }
    ready++;
    node.textContent = api.badgeId ? `ON THE MESH · ${api.badgeId}` : "FIRMWARE RUNNING";
    return true;
  });

  if (ready === 2 && !announced) {
    announced = true;
    readout.textContent = "Both badges are on the mesh. Press SELECT on either — then watch the other.";
    readoutLine.classList.add("is-live");
  } else if (!announced) {
    readout.textContent = `Bringing both badges onto the mesh… ${ready}/2 firmware instances ready`;
  }
}, 160);
