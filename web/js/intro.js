/* Five-stage opening: initialise, assemble, name, form the hero, hand over. */
(function () {
  "use strict";
  var root = document.documentElement;
  var intro = document.getElementById("intro");
  var canvas = document.getElementById("intro-canvas");
  var skip = document.getElementById("intro-skip");
  var status = document.getElementById("intro-status");
  var raf = 0, view, start = 0, DURATION = 5200;

  function finish() {
    if (!root.classList.contains("intro-running")) return;
    cancelAnimationFrame(raf);
    window.removeEventListener("keydown", onKey);
    window.removeEventListener("resize", onResize);
    root.classList.remove("intro-running");
    root.classList.add("ready");
    intro.hidden = true;
    intro.className = "intro";
    try { sessionStorage.setItem("agenthat.intro", "seen"); } catch (e) { /* storage blocked */ }
    document.dispatchEvent(new CustomEvent("intro:done"));
  }
  function onKey(e) { if (e.key === "Escape") finish(); }
  function onResize() { view = Mesh.fit(canvas); }

  function span(t, a, b) { return Mesh.clamp((t - a) / (b - a)); }
  function inOut(t) { return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }

  function frame(now) {
    if (!start) start = now;
    var t = now - start, c = view.ctx, w = view.w, h = view.h;
    c.clearRect(0, 0, w, h);

    // Stage 1: corner marks and coordinates.
    var boot = span(t, 0, 700) * (1 - span(t, 3500, 4200));
    c.strokeStyle = "rgba(160,164,168," + 0.5 * boot + ")";
    c.lineWidth = 1;
    var m = 32, l = 40 * Mesh.ease(span(t, 0, 800));
    [[m, m, 1, 1], [w - m, m, -1, 1], [m, h - m, 1, -1], [w - m, h - m, -1, -1]].forEach(function (q) {
      c.beginPath(); c.moveTo(q[0] + l * q[2], q[1]); c.lineTo(q[0], q[1]); c.lineTo(q[0], q[1] + l * q[3]); c.stroke();
    });
    c.fillStyle = "rgba(101,106,112," + boot + ")";
    c.font = "12px 'JetBrains Mono', monospace";
    c.fillText("x 0000  y 0000", m, m + 62);
    c.textAlign = "right";
    c.fillText(Math.round(w) + " × " + Math.round(h), w - m, h - m - 54);
    c.textAlign = "left";

    // Stages 2 to 4: the structure assembles, holds above the name, then travels to the hero.
    var travel = inOut(span(t, 3600, 4900));
    var centre = { x: w / 2, y: h * (w < 900 ? 0.36 : 0.4), width: Math.min(w * 0.82, h * 0.86) };
    var rest = Mesh.heroPose(w, h);
    var mix = function (a, b) { return a + (b - a) * travel; };
    Mesh.draw(c, {
      x: mix(centre.x, rest.x), y: mix(centre.y, rest.y), width: mix(centre.width, rest.width),
      yaw: -0.9 * (1 - Mesh.ease(span(t, 300, 3000))) - 0.22 * travel,
      pitch: 0.35 * (1 - Mesh.ease(span(t, 300, 3000))) + 0.06 * travel,
      assemble: span(t, 450, 2500),
      faces: span(t, 2100, 3000) * (1 - 0.55 * travel),
      scan: t > 2100 && t < 3300 ? span(t, 2100, 3300) : -1
    });

    intro.classList.toggle("show-name", t > 2400);
    intro.classList.toggle("leaving", t > 3700);
    root.classList.toggle("forming", t > 3900);
    status.textContent = t < 900 ? "Initialising workstation" : t < 2400 ? "Assembling structure" : "Workstation ready";

    if (t >= DURATION) finish(); else raf = requestAnimationFrame(frame);
  }

  function play() {
    window.scrollTo(0, 0);
    start = 0;
    intro.hidden = false;
    root.classList.remove("ready", "forming");
    root.classList.add("intro-running");
    view = Mesh.fit(canvas);
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    raf = requestAnimationFrame(frame);
  }

  skip.addEventListener("click", finish);
  window.Intro = { play: play };

  var seen = false;
  try { seen = sessionStorage.getItem("agenthat.intro") === "seen"; } catch (e) { /* storage blocked */ }
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!seen && !reduced && !location.hash) play();
  else root.classList.add("ready");
})();
