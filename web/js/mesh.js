/* WebGL renderer: the AgentHat emblem as brushed metal under studio light. */
(function () {
  "use strict";
  var H = window.HAT;

  // Geometry: domed front, mirrored shallow back, rim wall between them.
  var pos = [], nrm = [], tri = [];
  var n = H.v.length, DEPTH = 15;
  function push(i, z, nx, ny, nz) {
    var p = H.v[i];
    pos.push(p[0], p[1], z); nrm.push(nx, ny, nz);
    return pos.length / 3 - 1;
  }
  H.v.forEach(function (p, i) { push(i, p[2] + DEPTH, p[3], p[4], p[5]); });
  H.v.forEach(function (p, i) { push(i, -p[2] * .4 - DEPTH, p[3], p[4], -p[5]); });
  for (var t = 0; t < H.t.length; t += 3) {
    var a = H.t[t], b = H.t[t + 1], c = H.t[t + 2];
    tri.push(a, b, c, a + n, c + n, b + n);
  }
  H.rims.forEach(function (r) {
    for (var k = 0; k < r[1]; k++) {
      var i = r[0] + k, j = r[0] + (k + 1) % r[1];
      var dx = H.v[j][0] - H.v[i][0], dy = H.v[j][1] - H.v[i][1], l = Math.hypot(dx, dy) || 1;
      var area = 0;
      for (var m = 0; m < r[1]; m++) {
        var u = H.v[r[0] + m], v = H.v[r[0] + (m + 1) % r[1]];
        area += u[0] * v[1] - v[0] * u[1];
      }
      var s = area > 0 ? 1 : -1, nx = s * dy / l, ny = -s * dx / l;
      var q = [push(i, DEPTH, nx, ny, 0), push(j, DEPTH, nx, ny, 0), push(j, -DEPTH, nx, ny, 0), push(i, -DEPTH, nx, ny, 0)];
      tri.push(q[0], q[1], q[2], q[0], q[2], q[3]);
    }
  });

  var VS = [
    "attribute vec3 p, nm;",
    "uniform vec2 view; uniform float scale, yaw, pitch;",
    "varying vec3 vn, mp;",
    "vec3 turn(vec3 v){float c=cos(yaw),s=sin(yaw);v=vec3(v.x*c+v.z*s,v.y,-v.x*s+v.z*c);",
    " c=cos(pitch);s=sin(pitch);return vec3(v.x,v.y*c-v.z*s,v.y*s+v.z*c);}",
    "void main(){",
    " vec3 w=turn(p); float k=1900./(1900.-w.z); mp=p; vn=turn(nm);",
    " vec2 s=view*.5+w.xy*scale*k;",
    " gl_Position=vec4(s.x/view.x*2.-1.,1.-s.y/view.y*2.,-w.z/1500.,1.);",
    "}"].join("\n");

  var FS = [
    "precision mediump float; varying vec3 vn, mp;",
    "uniform vec2 sa, sb, sc; uniform float light;",
    "float side(vec2 a, vec2 b){return (b.x-a.x)*(mp.y-a.y)-(b.y-a.y)*(mp.x-a.x);}",
    "float box(float v,float c,float w){return smoothstep(w,0.,abs(v-c));}",
    "void main(){",
    " vec3 N=normalize(vn); if(N.z<0.) N=-N;",
    " float d1=side(sa,sb),d2=side(sb,sc),d3=side(sc,sa);",
    " bool fold=(d1>=0.&&d2>=0.&&d3>=0.)||(d1<=0.&&d2<=0.&&d3<=0.);",
    // Reflect a small studio: a wide softbox above, a narrow strip to the right, a dark floor.
    " vec3 R=reflect(vec3(0.,0.,-1.),N); float up=-R.y, rx=R.x+light;",
    " float env=.19+.40*smoothstep(-.7,.9,up);",
    " env+=box(up,.55,.42)*.42+box(rx,.72,.16)*.55+box(rx,-.85,.3)*.22;",
    " float grain=fract(sin(floor((mp.y+mp.x*.18)*1.7)*91.7)*4375.5);",
    " float grad=clamp(.62-(mp.x*.6+mp.y*1.4)/950.,0.,1.);",
    " vec3 col=vec3(.93,.95,.98)*(env*(.55+.75*grad))*(.965+.07*grain);",
    " col+=pow(1.-N.z,3.)*.35;",
    " if(fold) col=col*.28+.07;",
    " gl_FragColor=vec4(col,1.);",
    "}"].join("\n");

  function create(canvas) {
    var gl = canvas.getContext("webgl", { antialias: true, alpha: true });
    var view = { w: 0, h: 0, d: 1 }, U = {}, count = tri.length;

    function fit() {
      view.d = Math.min(window.devicePixelRatio || 1, 2);
      view.w = canvas.clientWidth; view.h = canvas.clientHeight;
      canvas.width = Math.round(view.w * view.d); canvas.height = Math.round(view.h * view.d);
      if (gl) gl.viewport(0, 0, canvas.width, canvas.height);
    }
    fit();
    if (!gl) {
      // No WebGL: show the flat emblem in the same place.
      return { fit: fit, draw: function () {
        var c = canvas.getContext("2d"), s = view.w * 0.72 / 900;
        c.setTransform(view.d, 0, 0, view.d, 0, 0);
        c.clearRect(0, 0, view.w, view.h);
        c.fillStyle = "#b4b8be";
        H.parts.forEach(function (part) {
          c.beginPath();
          part.forEach(function (q, k) { c[k ? "lineTo" : "moveTo"](view.w / 2 + (q[0] - 512) * s, view.h / 2 + (q[1] - 505) * s); });
          c.fill();
        });
      } };
    }
    function shader(type, code) { var s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); return s; }
    var prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog); gl.useProgram(prog);
    [["p", pos], ["nm", nrm]].forEach(function (at) {
      var loc = gl.getAttribLocation(prog, at[0]);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(at[1]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 0, 0);
    });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(tri), gl.STATIC_DRAW);
    ["view", "scale", "yaw", "pitch", "light", "sa", "sb", "sc"].forEach(function (u) { U[u] = gl.getUniformLocation(prog, u); });
    gl.uniform2fv(U.sa, H.shade[0]); gl.uniform2fv(U.sb, H.shade[1]); gl.uniform2fv(U.sc, H.shade[2]);
    gl.enable(gl.DEPTH_TEST);

    /* o: yaw, pitch, light (moves the studio reflections) */
    function draw(o) {
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform2f(U.view, view.w, view.h);
      gl.uniform1f(U.scale, view.w * 0.72 / 900);
      gl.uniform1f(U.yaw, o.yaw); gl.uniform1f(U.pitch, o.pitch); gl.uniform1f(U.light, o.light);
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, 0);
    }
    return { fit: fit, draw: draw };
  }
  window.Mesh = { create: create };
})();
