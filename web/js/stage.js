/* Hero stage: the mark assembles on load, then scrolling drives the story. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var hero = $("top"), canvas = $("hero-canvas"), aura = $("aura"), open = $("h-open"), end = $("h-end");
  var caps = hero.querySelectorAll(".h-cap"), line = end.querySelector("p"), shot = end.querySelector("figure");
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var mesh = Mesh.create(canvas);
  var p = 0, began = 0, raf = 0, visible = true;

  function span(a, b) { return Mesh.clamp((p - a) / (b - a)); }
  function smooth(t) { return t * t * (3 - 2 * t); }
  function mix(a, b, t) { return a + (b - a) * t; }
  function still() { return reduced.matches || window.innerHeight < 560; }
  function target() {
    var r = hero.getBoundingClientRect();
    return Mesh.clamp(-r.top / Math.max(1, r.height - window.innerHeight));
  }
  function show(el, o, y) { el.style.opacity = o.toFixed(3); el.style.transform = "translate3d(0," + y.toFixed(1) + "px,0)"; }

  function paint(now) {
    if (!began) began = now;
    var fixed = still(), t = (now - began) / 1000;
    hero.classList.toggle("still", fixed);
    /* Ease toward the scroll position so the motion glides. */
    p = fixed ? 0 : p + (target() - p) * 0.11;
    var w = mesh.view.w, h = mesh.view.h, wide = w >= 900;
    var born = fixed ? 1 : Mesh.ease(Mesh.clamp(t / 1.7));
    var centre = smooth(span(0.04, 0.3)), leave = smooth(span(0.68, 0.82));
    var x = mix(wide ? w * 0.65 : w * 0.5, w * 0.5, centre);
    var y = mix(wide ? h * 0.52 : h * 0.29, h * 0.42, centre) - leave * h * 0.5;
    var size = mix(wide ? Math.min(w * 0.31, h * 0.66) : w * 0.86, Math.min(w * 0.86, h * 1.05), centre);
    var solid = fixed ? 1 : smooth(Mesh.clamp((t - 0.9) / 1.2));
    mesh.draw({
      x: x, y: y, width: size,
      yaw: -0.3 + (fixed ? 0 : Math.sin(t * 0.4) * 0.12) + smooth(span(0.08, 0.66)) * Math.PI * 2,
      pitch: 0.08 + Math.sin(span(0.08, 0.66) * Math.PI) * 0.22,
      assemble: born, faces: solid, scan: -1
    });
    var d = size * 1.5;
    aura.style.width = aura.style.height = d.toFixed(0) + "px";
    aura.style.transform = "translate3d(" + (x - d / 2).toFixed(1) + "px," + (y - d / 2).toFixed(1) + "px,0)";
    aura.style.opacity = (born * (1 - leave) * mix(0.75, 0.4, centre)).toFixed(3);
    canvas.style.opacity = (1 - leave).toFixed(3);
    if (fixed) { open.style.opacity = 1; open.style.transform = ""; open.style.visibility = ""; return; }

    var gone = smooth(span(0.03, 0.17));
    show(open, 1 - gone, -gone * 120);
    open.style.visibility = gone > 0.99 ? "hidden" : "";
    [[0.22, 0.46], [0.48, 0.68]].forEach(function (k, i) {
      var a = smooth(span(k[0], k[0] + 0.07)), b = smooth(span(k[1] - 0.06, k[1]));
      show(caps[i], a * (1 - b), (1 - a) * 60 - b * 60);
    });
    var rise = smooth(span(0.72, 0.93));
    show(line, smooth(span(0.72, 0.82)), (1 - rise) * 60);
    shot.style.opacity = smooth(span(0.7, 0.82)).toFixed(3);
    shot.style.transform = "perspective(1600px) translate3d(0," + ((1 - rise) * h * 0.55).toFixed(1) + "px,0) rotateX(" + ((1 - rise) * 26).toFixed(2) + "deg) scale(" + mix(0.78, 1, rise).toFixed(3) + ")";
  }
  function loop(now) { paint(now); raf = requestAnimationFrame(loop); }
  function run() {
    cancelAnimationFrame(raf);
    if (still()) { paint(performance.now()); return; }
    if (visible && !document.hidden) raf = requestAnimationFrame(loop);
  }

  document.documentElement.classList.add("ready");
  window.addEventListener("resize", function () { mesh.fit(); run(); });
  document.addEventListener("visibilitychange", run);
  reduced.addEventListener("change", run);
  new IntersectionObserver(function (es) { visible = es[0].isIntersecting; run(); }).observe(hero);
  window.Intro = { play: function () { window.scrollTo({ top: 0, behavior: "instant" }); p = 0; began = 0; run(); } };
  run();
})();
