/* Active section marker and the small-screen menu. */
(function () {
  "use strict";
  var bar = document.getElementById("bar");
  var toggle = document.getElementById("menu-toggle");
  var links = Array.prototype.slice.call(document.querySelectorAll(".bar-links a"));
  var marker = document.getElementById("marker");
  var sections = Array.prototype.slice.call(document.querySelectorAll("main > section[data-nav]"));
  var current = null, queued = false;

  function place() {
    var a = links.filter(function (l) { return l.dataset.key === current; })[0];
    if (!a) { marker.style.opacity = 0; return; }
    marker.style.opacity = 1;
    marker.style.width = a.offsetWidth + 24 + "px";
    marker.style.transform = "translateX(" + (a.offsetLeft - 12) + "px)";
  }
  function light() {
    var over = window.scrollY < document.getElementById("top").offsetHeight - bar.offsetHeight && !bar.classList.contains("open");
    bar.classList.toggle("on-light", over);
    bar.classList.toggle("scrolled", !over);
  }
  function update() {
    queued = false;
    var line = window.innerHeight * 0.4, key = null;
    sections.forEach(function (s) { if (s.getBoundingClientRect().top <= line) key = s.dataset.nav; });
    light();
    if (key === current) return;
    current = key;
    links.forEach(function (l) {
      if (l.dataset.key === key) l.setAttribute("aria-current", "true");
      else l.removeAttribute("aria-current");
    });
    place();
  }
  function setMenu(open) {
    bar.classList.toggle("open", open);
    toggle.setAttribute("aria-expanded", String(open));
    light();
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    document.documentElement.classList.toggle("menu-open", open);
  }

  toggle.addEventListener("click", function () { setMenu(!bar.classList.contains("open")); });
  bar.addEventListener("click", function (e) { if (e.target.closest("a")) setMenu(false); });
  window.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && bar.classList.contains("open")) { setMenu(false); toggle.focus(); }
  });
  window.addEventListener("scroll", function () { if (!queued) { queued = true; requestAnimationFrame(update); } }, { passive: true });
  window.addEventListener("resize", function () { if (window.innerWidth > 1100) setMenu(false); place(); });
  document.fonts.ready.then(place);
  update();
})();
