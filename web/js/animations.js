/* Scroll-linked reveals. */
(function () {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  function clamp(t) { return t < 0 ? 0 : t > 1 ? 1 : t; }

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

  // Statement lines and the research chain fill in as you scroll.
  var lines = Array.prototype.slice.call(document.querySelectorAll(".statement > span"));
  var chain = document.querySelector(".chain");
  var links = Array.prototype.slice.call(chain.children);
  function progress() {
    var vh = window.innerHeight;
    lines.forEach(function (el) {
      var p = reduced.matches ? 1 : clamp((vh * 0.92 - el.getBoundingClientRect().top) / (vh * 0.5));
      el.style.setProperty("--fill", (p * 100).toFixed(1) + "%");
    });
    links.forEach(function (li) { li.classList.toggle("lit", li.getBoundingClientRect().top < vh * 0.72); });
  }
  window.addEventListener("scroll", function () { requestAnimationFrame(progress); }, { passive: true });
  window.addEventListener("resize", progress);
  progress();
})();
