/* Illustrative agent session with a real approval choice. Nothing here touches a network. */
(function () {
  "use strict";
  var log = document.getElementById("log");
  var term = document.getElementById("term");
  var browser = document.getElementById("browser-body");
  var steps = Array.prototype.slice.call(document.querySelectorAll("#plan li"));
  var gate = document.getElementById("gate");
  var state = document.getElementById("run-state");
  var replay = document.getElementById("replay");
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var timer = 0, queue = [], clock = 0;

  function ev(type, text, kind, fx) { return { type: type, text: text, kind: kind || "", fx: fx }; }
  function step(n, s) { return function () { steps[n].dataset.state = s; }; }
  function print(lines) { return function () { term.textContent += lines.join("\n") + "\n"; }; }

  var opening = [
    ev("task.started", "Map the public surface of app.example.com"),
    ev("task.plan_ready", "Plan ready: 3 steps"),
    ev("step.started", "Confirm the host answers", "", step(0, "run")),
    ev("tool.started", "dns_lookup app.example.com", "", print(["$ dns_lookup app.example.com", "203.0.113.24"])),
    ev("tool.completed", "http_request HEAD returned 200", "ok", function () {
      browser.innerHTML = "<b>HEAD https://app.example.com/</b><span>HTTP/1.1 200 OK</span><span>content-type: text/html</span><span>server: nginx</span><span>strict-transport-security: missing</span>";
    }),
    ev("tool.denied", "Denied by policy: cdn.example.net is out of scope", "deny"),
    ev("step.completed", "Host confirmed in scope", "ok", step(0, "done")),
    ev("step.started", "Identify exposed services", "", step(1, "run")),
    ev("approval.requested", "run_external_tool nmap needs your approval", "wait")
  ];
  var approved = [
    ev("tool.approved", "Approval granted: nmap", "ok"),
    ev("tool.started", "nmap service scan", "", print(["$ nmap -sV -Pn -T3 --top-ports 100 app.example.com"])),
    ev("tool.output", "2 open ports", "", print(["PORT    STATE SERVICE  VERSION", "80/tcp  open  http     nginx", "443/tcp open  ssl/http nginx"])),
    ev("step.completed", "Services recorded as observations", "ok", step(1, "done")),
    ev("step.started", "Draft findings for review", "", step(2, "run")),
    ev("tool.completed", "create_finding_draft: missing HSTS header (draft)", "ok"),
    ev("step.completed", "Waiting for you to confirm the draft", "ok", step(2, "done")),
    ev("task.completed", "Task completed", "ok")
  ];
  var rejected = [
    ev("tool.rejected", "Approval rejected: nmap", "deny", print(["# nmap was not run"])),
    ev("step.completed", "Service scan skipped", "", step(1, "skip")),
    ev("step.started", "Draft findings for review", "", step(2, "run")),
    ev("tool.completed", "create_finding_draft: missing HSTS header (draft)", "ok"),
    ev("step.completed", "Waiting for you to confirm the draft", "ok", step(2, "done")),
    ev("task.completed", "Task completed without the scan", "ok")
  ];

  function emit(e) {
    clock += 2;
    var li = document.createElement("li");
    li.className = e.kind;
    [("0" + Math.floor(clock / 60)).slice(-2) + ":" + ("0" + (clock % 60)).slice(-2), e.type, e.text].forEach(function (v) {
      var s = document.createElement("span"); s.textContent = v; li.appendChild(s);
    });
    log.appendChild(li);
    log.scrollTop = log.scrollHeight;
    if (e.fx) e.fx();
    term.scrollTop = term.scrollHeight;
    if (e.type === "approval.requested") { gate.hidden = false; state.textContent = "Waiting for approval"; }
    else if (e.type === "task.completed") state.textContent = "Completed";
    else state.textContent = "Running";
  }

  function next() {
    if (!queue.length) return;
    emit(queue.shift());
    if (reduced.matches) next(); else timer = setTimeout(next, 720);
  }
  function start() {
    clearTimeout(timer);
    log.textContent = ""; term.textContent = ""; clock = 0;
    browser.innerHTML = "<span>No page requested yet</span>";
    steps.forEach(function (s) { delete s.dataset.state; });
    gate.hidden = true;
    queue = opening.slice();
    next();
  }
  function decide(list) {
    gate.hidden = true;
    queue = list.slice();
    replay.focus({ preventScroll: true });
    next();
  }

  document.getElementById("approve").addEventListener("click", function () { decide(approved); });
  document.getElementById("reject").addEventListener("click", function () { decide(rejected); });
  replay.addEventListener("click", start);
  var once = new IntersectionObserver(function (es) {
    if (es[0].isIntersecting) { once.disconnect(); start(); }
  }, { threshold: 0.3 });
  once.observe(document.getElementById("console"));
})();
