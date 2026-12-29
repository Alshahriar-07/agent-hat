/* Full-size screenshot viewer. */
(function () {
  "use strict";
  var dialog = document.getElementById("zoom"), big = document.getElementById("zoom-img");
  var open = document.getElementById("ws-zoom"), screen = document.getElementById("ws-screen");
  function zoom() {
    var img = screen.querySelector(".shot.on img");
    if (!img || !dialog.showModal) return;
    big.src = img.dataset.full; big.alt = img.alt; dialog.showModal();
  }
  open.addEventListener("click", zoom);
  screen.addEventListener("click", function (e) { if (e.target.tagName === "IMG") zoom(); });
  document.getElementById("zoom-close").addEventListener("click", function () { dialog.close(); });
  dialog.addEventListener("click", function (e) { if (e.target === dialog) dialog.close(); });
  /* The terminal tab is an illustration, so it has no capture to enlarge. */
  new MutationObserver(function () { open.hidden = !screen.querySelector(".shot.on img"); })
    .observe(screen, { subtree: true, attributes: true, attributeFilter: ["class"] });
})();
