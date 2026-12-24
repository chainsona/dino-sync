// The landing page is intentionally static. This tiny button ripple/reveal
// script exists so the "Play" CTA gets a deliberate press state.
for (const link of document.querySelectorAll(".button")) {
  link.addEventListener("click", () => {
    link.animate(
      [{ transform: "translateY(0)" }, { transform: "translateY(2px)" }, { transform: "translateY(0)" }],
      { duration: 180, easing: "ease-out" },
    );
  });
}
