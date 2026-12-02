"use strict";
// Keynote-style pitch deck. Same rules as app.js: no inline script or style, no third-party origins.

const stage = document.getElementById("stage");
const slides = Array.from(stage.querySelectorAll(".slide"));
let current = 0;

function fit() {
  const scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
  // CSSOM writes are allowed under style-src 'self'.
  stage.style.transform = `scale(${scale}) translate(-50%, -50%)`;
}

function show(index) {
  current = Math.max(0, Math.min(slides.length - 1, index));
  slides.forEach((slide, n) => { slide.hidden = n !== current; });
  document.getElementById("counter").textContent = `${current + 1} / ${slides.length}`;
  history.replaceState(null, "", `#${current + 1}`);
}

function fromHash() {
  const wanted = parseInt(location.hash.slice(1), 10);
  return Number.isFinite(wanted) ? wanted - 1 : 0;
}

document.getElementById("prev").addEventListener("click", () => show(current - 1));
document.getElementById("next").addEventListener("click", () => show(current + 1));
document.getElementById("full").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen().catch(() => {});
});
stage.addEventListener("click", (event) => {
  if (event.target.closest("a")) return;
  show(current + 1);
});
document.addEventListener("keydown", (event) => {
  if (["ArrowRight", "PageDown", " ", "Enter"].includes(event.key)) { event.preventDefault(); show(current + 1); }
  else if (["ArrowLeft", "PageUp", "Backspace"].includes(event.key)) { event.preventDefault(); show(current - 1); }
  else if (event.key === "Home") show(0);
  else if (event.key === "End") show(slides.length - 1);
  else if (event.key === "f") document.getElementById("full").click();
});
window.addEventListener("resize", fit);
window.addEventListener("hashchange", () => { if (fromHash() !== current) show(fromHash()); });

fit();
show(fromHash());
