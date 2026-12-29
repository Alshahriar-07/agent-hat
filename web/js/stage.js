/* The emblem turns into place once, then only answers the pointer. */
(function () {
  "use strict";
  var hero = document.getElementById("top");
  var mesh = Mesh.create(document.getElementById("hero-canvas"));
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var aim = { x: 0, y: 0 }, at = { x: 0, y: 0 }, began = null, raf = 0;

  function frame(now) {
    raf = 0;
    if (began === null) began = now;
    var t = reduced.matches ? 1 : Math.min((now - began) / 2200, 1);
    var left = Math.pow(1 - t, 3);
    at.x += (aim.x - at.x) * 0.06;
    at.y += (aim.y - at.y) * 0.06;
    mesh.draw({ yaw: -0.24 - 0.75 * left + at.x * 0.3, pitch: 0.08 + 0.18 * left - at.y * 0.18, light: 1.1 * left + at.x * 0.35 });
    // Stop drawing once everything has settled.
    if (t < 1 || Math.abs(aim.x - at.x) + Math.abs(aim.y - at.y) > 0.002) wake();
  }
  function wake() { if (!raf) raf = requestAnimationFrame(frame); }

  hero.addEventListener("pointermove", function (e) {
    if (reduced.matches || e.pointerType === "touch") return;
    aim.x = e.clientX / window.innerWidth - 0.5;
    aim.y = e.clientY / window.innerHeight - 0.5;
    wake();
  });
  hero.addEventListener("pointerleave", function () { aim.x = aim.y = 0; wake(); });
  window.addEventListener("resize", function () { mesh.fit(); wake(); });
  document.documentElement.classList.add("ready");
  wake();
})();
