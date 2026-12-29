/* Evidence integrity demo: SHA-256 at ingest, compared again on verify. */
(function () {
  "use strict";
  var input = document.getElementById("evidence");
  var live = document.getElementById("hash-now");
  var stored = document.getElementById("hash-stored");
  var verdict = document.getElementById("verdict");
  var box = document.getElementById("integrity");
  var storedValue = "", ticket = 0;

  if (!(window.crypto && crypto.subtle)) {
    verdict.textContent = "This browser only hashes on https or localhost, so the demo is off.";
    input.readOnly = true;
    document.getElementById("ingest").disabled = true;
    return;
  }

  function sha(text) {
    return crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
    });
  }
  function update(ingest) {
    var mine = ++ticket;
    sha(input.value).then(function (h) {
      if (mine !== ticket) return;
      if (ingest) { storedValue = h; stored.textContent = h; }
      live.textContent = h;
      var same = h === storedValue;
      box.dataset.ok = String(same);
      verdict.textContent = same ? "Verified: the content matches what was ingested."
        : "Changed: the content no longer matches the stored hash.";
    });
  }
  input.addEventListener("input", function () { update(false); });
  document.getElementById("ingest").addEventListener("click", function () { update(true); });
  update(true);
})();
