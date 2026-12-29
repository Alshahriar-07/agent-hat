/* Hero render loop and scroll-linked reveals. */
(function () {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var root = document.documentElement;
  var hero = document.getElementById("top");
  var canvas = document.getElementById("hero-canvas");
  var view = Mesh.fit(canvas);
  var target = { x: 0, y: 0 }, cur = { x: 0, y: 0 };
  var visible = true, raf = 0, began = 0;

  function paint(now) {
    if (!began) began = now;
    var t = (now - began) / 1000, still = reduced.matches;
    cur.x += (target.x - cur.x) * 0.06;
    cur.y += (target.y - cur.y) * 0.06;
    var pose = Mesh.heroPose(view.w, view.h);
    var sweep = (t % 7) / 2.2;
    view.ctx.clearRect(0, 0, view.w, view.h);
    Mesh.draw(view.ctx, {
      x: pose.x + cur.x * 14, y: pose.y + cur.y * 10, width: pose.width,
      // The sine starts at zero so the first frame matches the intro's last.
      yaw: -0.22 + (still ? 0 : Math.sin(t * 0.45) * 0.14) + cur.x * 0.32,
      pitch: 0.06 - cur.y * 0.22,
      assemble: 1, faces: 0.45,
      scan: !still && t > 1 && sweep < 1 ? sweep : -1
    });
  }
  function loop(now) { paint(now); raf = requestAnimationFrame(loop); }
  function run() {
    cancelAnimationFrame(raf);
    if (reduced.matches) { paint(performance.now()); return; }
    if (visible && !document.hidden && !root.classList.contains("intro-running")) raf = requestAnimationFrame(loop);
  }

  hero.addEventListener("pointermove", function (e) {
    if (reduced.matches || e.pointerType === "touch") return;
    target.x = e.clientX / window.innerWidth - 0.5;
    target.y = e.clientY / window.innerHeight - 0.5;
  });
  hero.addEventListener("pointerleave", function () { target.x = target.y = 0; });
  window.addEventListener("resize", function () { view = Mesh.fit(canvas); paint(performance.now()); });
  document.addEventListener("visibilitychange", run);
  document.addEventListener("intro:done", function () { began = 0; view = Mesh.fit(canvas); paint(performance.now()); run(); });
  reduced.addEventListener("change", run);
  new IntersectionObserver(function (es) { visible = es[0].isIntersecting; run(); }).observe(hero);
  paint(performance.now());

  // Composed groups reveal together; CSS staggers their children.
  var reveal = new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (e.isIntersecting) { e.target.classList.add("in"); reveal.unobserve(e.target); }
    });
  }, { threshold: 0.18 });
  document.querySelectorAll("[data-reveal]").forEach(function (el) { reveal.observe(el); });

  // Scroll-linked drift for the oversized type.
  var drifters = Array.prototype.slice.call(document.querySelectorAll("[data-drift]"));
  var queued = false;
  function drift() {
    queued = false;
    if (reduced.matches) return;
    var mid = window.innerHeight / 2;
    drifters.map(function (el) {
      var r = el.parentElement.getBoundingClientRect();
      return [el, ((r.top + r.height / 2 - mid) / window.innerHeight) * Number(el.dataset.drift)];
    }).forEach(function (p) { p[0].style.transform = "translate3d(" + p[1].toFixed(1) + "px,0,0)"; });
  }
  window.addEventListener("scroll", function () { if (!queued) { queued = true; requestAnimationFrame(drift); } }, { passive: true });
  drift();
})();
