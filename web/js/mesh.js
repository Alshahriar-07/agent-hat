/* Renders the AgentHat mark as a domed wireframe on a 2D canvas. */
(function () {
  "use strict";
  var H = window.HAT;
  var N = H.v.length;
  var seed = 41;
  function rand() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }

  // Starting position and arrival delay for every vertex (used by the intro).
  var from = H.v.map(function (p) {
    return {
      x: p[0] + (rand() - 0.5) * 1500,
      y: p[1] + (rand() - 0.5) * 900,
      z: (rand() - 0.5) * 900,
      d: ((p[0] + 512) / 1024) * 0.45 + rand() * 0.15
    };
  });
  var px = new Float32Array(N), py = new Float32Array(N), pz = new Float32Array(N);

  function clamp(t) { return t < 0 ? 0 : t > 1 ? 1 : t; }
  function ease(t) { return 1 - Math.pow(1 - t, 3); }

  /* opts: x, y (centre), width, yaw, pitch, assemble 0..1, faces 0..1, scan 0..1 or -1 */
  function draw(ctx, o) {
    var s = o.width / 900, cy = Math.cos(o.yaw), sy = Math.sin(o.yaw);
    var cx = Math.cos(o.pitch), sx = Math.sin(o.pitch);
    var i, k;

    for (i = 0; i < N; i++) {
      var p = H.v[i], f = from[i];
      var a = ease(clamp((o.assemble - f.d) / 0.4));
      var x = f.x + (p[0] - f.x) * a, y = f.y + (p[1] - f.y) * a, z = f.z + (p[2] - f.z) * a;
      var x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
      var y1 = y * cx - z1 * sx, z2 = y * sx + z1 * cx;
      var persp = 1900 / (1900 - z2);
      px[i] = o.x + x1 * s * persp;
      py[i] = o.y + y1 * s * persp;
      pz[i] = z2;
    }

    ctx.lineJoin = "round";
    // Faces, lit from the upper left.
    if (o.faces > 0) {
      for (k = 0; k < H.t.length; k++) {
        var t = H.t[k], i0 = t[0], i1 = t[1], i2 = t[2];
        var ux = px[i1] - px[i0], uy = py[i1] - py[i0], uz = (pz[i1] - pz[i0]) * s;
        var vx = px[i2] - px[i0], vy = py[i2] - py[i0], vz = (pz[i2] - pz[i0]) * s;
        var nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        var len = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
        if (nz < 0) { nx = -nx; ny = -ny; nz = -nz; }
        var light = clamp((-0.55 * nx - 0.6 * ny + 0.58 * nz) / len);
        var v = Math.round((t[3] ? 20 : 46) + light * (t[3] ? 45 : 150));
        ctx.beginPath();
        ctx.moveTo(px[i0], py[i0]); ctx.lineTo(px[i1], py[i1]); ctx.lineTo(px[i2], py[i2]);
        ctx.closePath();
        ctx.fillStyle = "rgba(" + v + "," + (v + 3) + "," + (v + 7) + "," + (0.9 * o.faces) + ")";
        ctx.fill();
      }
    }

    // Wire.
    ctx.beginPath();
    for (k = 0; k < H.t.length; k++) {
      var w = H.t[k];
      ctx.moveTo(px[w[0]], py[w[0]]); ctx.lineTo(px[w[1]], py[w[1]]);
      ctx.lineTo(px[w[2]], py[w[2]]); ctx.closePath();
    }
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = "rgba(190,200,208," + (0.2 - 0.07 * o.faces) * (0.12 + 0.88 * Math.pow(clamp(o.assemble), 3)) + ")";
    ctx.stroke();

    // Outlines.
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = "rgba(241,242,243," + 0.75 * clamp(o.assemble * 1.4 - 0.4) + ")";
    H.loops.forEach(function (loop) {
      ctx.beginPath();
      loop.forEach(function (id, n) { ctx[n ? "lineTo" : "moveTo"](px[id], py[id]); });
      ctx.closePath();
      ctx.stroke();
    });

    // Nodes; the scan band lights the ones it passes over.
    var band = o.scan >= 0 ? o.x + (o.scan - 0.5) * o.width * 1.5 : -1e9;
    for (i = 0; i < N; i++) {
      var near = clamp(1 - Math.abs(px[i] - band) / (o.width * 0.06));
      if (near > 0) {
        ctx.fillStyle = "rgba(53,208,224," + near + ")";
        ctx.fillRect(px[i] - 2, py[i] - 2, 4, 4);
      } else if (i % 3 === 0 || o.assemble < 1) {
        ctx.fillStyle = "rgba(241,242,243," + (o.assemble < 1 ? 0.7 : 0.45) + ")";
        ctx.fillRect(px[i] - 1, py[i] - 1, 2, 2);
      }
    }
  }

  /* Size a canvas to its CSS box at device resolution. */
  function fit(canvas) {
    var r = canvas.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(r.width * d);
    canvas.height = Math.round(r.height * d);
    var ctx = canvas.getContext("2d");
    ctx.setTransform(d, 0, 0, d, 0, 0);
    return { ctx: ctx, w: r.width, h: r.height };
  }

  /* Where the object rests inside the hero, shared by the intro and the hero loop. */
  function heroPose(w, h) {
    if (w < 900) return { x: w * 0.55, y: h * 0.32, width: w * 1.02 };
    var width = Math.min(w * 0.56, h * 1.2);
    return { x: w * 0.685, y: h * 0.34, width: width };
  }

  window.Mesh = { draw: draw, fit: fit, heroPose: heroPose, clamp: clamp, ease: ease };
})();
