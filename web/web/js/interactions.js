/* Environment tabs and the provider index. */
(function () {
  "use strict";

  function tabs(list, onSelect) {
    var items = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    function select(tab, focus) {
      items.forEach(function (t) {
        var on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
      });
      if (focus) tab.focus();
      onSelect(tab);
    }
    list.addEventListener("click", function (e) {
      var t = e.target.closest('[role="tab"]');
      if (t) select(t);
    });
    list.addEventListener("keydown", function (e) {
      var i = items.indexOf(document.activeElement), n = null;
      if (i < 0) return;
      if (e.key === "ArrowDown" || e.key === "ArrowRight") n = (i + 1) % items.length;
      else if (e.key === "ArrowUp" || e.key === "ArrowLeft") n = (i - 1 + items.length) % items.length;
      else if (e.key === "Home") n = 0;
      else if (e.key === "End") n = items.length - 1;
      if (n !== null) { e.preventDefault(); select(items[n], true); }
    });
    select(items[0]);
  }

  tabs(document.getElementById("env-tabs"), function (tab) {
    document.querySelectorAll(".env-panel").forEach(function (p) {
      p.hidden = p.id !== tab.getAttribute("aria-controls");
    });
  });

  var detail = document.getElementById("provider-detail");
  tabs(document.getElementById("provider-tabs"), function (tab) {
    var d = tab.dataset;
    detail.querySelector("[data-f=name]").textContent = tab.textContent;
    detail.querySelector("[data-f=where]").textContent = d.where;
    detail.querySelector("[data-f=url]").textContent = d.url;
    detail.querySelector("[data-f=key]").textContent = d.key;
    detail.querySelector("[data-f=tools]").textContent = d.tools;
    detail.setAttribute("aria-labelledby", tab.id);
  });

  var copy = document.getElementById("copy");
  copy.addEventListener("click", function () {
    var code = document.getElementById("commands");
    var done = function (ok) {
      copy.textContent = ok ? "Copied" : "Select and copy manually";
      setTimeout(function () { copy.textContent = "Copy commands"; }, 2200);
    };
    var fallback = function () {
      var range = document.createRange(), sel = window.getSelection();
      range.selectNodeContents(code); sel.removeAllRanges(); sel.addRange(range);
      done(document.execCommand("copy"));
    };
    if (navigator.clipboard) navigator.clipboard.writeText(code.textContent).then(function () { done(true); }, fallback);
    else fallback();
  });

  document.getElementById("replay-intro").addEventListener("click", function () { window.Intro.play(); });
})();
