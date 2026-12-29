/* Pinned tour of the app: scrolling picks the screen; buttons jump to it. */
(function () {
  "use strict";
  var section = document.getElementById("workstation");
  var buttons = Array.prototype.slice.call(document.querySelectorAll("#ws-nav button"));
  var shots = Array.prototype.slice.call(document.querySelectorAll(".shot"));
  var screen = document.getElementById("ws-screen");
  var title = document.getElementById("ws-h"), text = document.getElementById("ws-p");
  var wide = window.matchMedia("(min-width: 1101px) and (min-height: 640px)");
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var current = -1, queued = false;

  function pinned() { return wide.matches && !reduced.matches; }
  function show(i) {
    if (i === current) return;
    current = i;
    buttons.forEach(function (b, n) { b.setAttribute("aria-pressed", String(n === i)); });
    shots.forEach(function (s, n) { s.classList.toggle("on", n === i); s.classList.toggle("past", n < i); });
    title.textContent = buttons[i].dataset.title;
    text.textContent = buttons[i].dataset.text;
    screen.classList.remove("sweep"); void screen.offsetWidth; screen.classList.add("sweep");
  }
  function update() {
    queued = false;
    if (!pinned()) { screen.style.transform = ""; shots.forEach(function (s) { s.style.removeProperty("--zoom"); }); return; }
    var r = section.getBoundingClientRect(), vh = window.innerHeight;
    var p = Math.min(Math.max(-r.top / (r.height - vh), 0), 0.9999);
    var i = Math.floor(p * buttons.length), local = p * buttons.length - i;
    show(i);
    // The screen swings flat as the section arrives, then eases into a detail.
    var arrive = 1 - Math.min(Math.max(r.top / vh, 0), 1);
    var tilt = Math.pow(1 - arrive, 2);
    screen.style.transform = "rotateY(" + (-4 - 24 * tilt).toFixed(2) + "deg) rotateX(" + (1.5 + 14 * tilt).toFixed(2) + "deg) scale(" + (0.86 + 0.14 * arrive).toFixed(3) + ")";
    shots[i].style.setProperty("--zoom", (1 + 0.14 * Math.max(0, local - 0.3)).toFixed(3));
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(update); } }

  buttons.forEach(function (b, i) {
    b.addEventListener("click", function () {
      if (!pinned()) { show(i); return; }
      var top = section.getBoundingClientRect().top + window.scrollY;
      window.scrollTo({ top: top + (section.offsetHeight - window.innerHeight) * (i + 0.3) / buttons.length, behavior: "smooth" });
    });
  });
  window.addEventListener("scroll", queue, { passive: true });
  window.addEventListener("resize", queue);
  show(0);
  update();
})();
