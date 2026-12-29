/* WebGL renderer: the AgentHat mark as a lit, domed metal solid. */
(function () {
  "use strict";
  var H = window.HAT;
  function clamp(t) { return t < 0 ? 0 : t > 1 ? 1 : t; }
  function ease(t) { return 1 - Math.pow(1 - t, 3); }

  // Geometry: domed front, mirrored shallow back, rim wall between them.
  var seed = 41;
  function rand() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
  var from = H.v.map(function (p) {
    return [p[0] + (rand() - .5) * 1500, p[1] + (rand() - .5) * 900, (rand() - .5) * 900,
      ((p[0] + 512) / 1024) * .45 + rand() * .15];
  });
  var pos = [], nrm = [], src = [], tri = [], wire = [], rimLine = [];
  var n = H.v.length, DEPTH = 15;
  function push(i, z, nx, ny, nz) {
    var p = H.v[i];
    pos.push(p[0], p[1], z); nrm.push(nx, ny, nz); src.push.apply(src, from[i]);
    return pos.length / 3 - 1;
  }
  H.v.forEach(function (p, i) { push(i, p[2] + DEPTH, p[3], p[4], p[5]); });
  H.v.forEach(function (p, i) { push(i, -p[2] * .4 - DEPTH, p[3], p[4], -p[5]); });
  for (var t = 0; t < H.t.length; t += 3) {
    var a = H.t[t], b = H.t[t + 1], c = H.t[t + 2];
    tri.push(a, b, c, a + n, c + n, b + n);
    if (t % 9 === 0) wire.push(a, b, b, c, c, a);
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
      rimLine.push(i, j);
    }
  });

  var VS = [
    "attribute vec3 p, nm; attribute vec4 src;",
    "uniform vec2 view, centre; uniform float scale, yaw, pitch, assemble, size;",
    "varying vec3 vn, mp; varying float sx;",
    "vec3 turn(vec3 v){float c=cos(yaw),s=sin(yaw);v=vec3(v.x*c+v.z*s,v.y,-v.x*s+v.z*c);",
    " c=cos(pitch);s=sin(pitch);return vec3(v.x,v.y*c-v.z*s,v.y*s+v.z*c);}",
    "void main(){",
    " float a=clamp((assemble-src.w)/.4,0.,1.);a=1.-pow(1.-a,3.);",
    " vec3 w=turn(mix(src.xyz,p,a));float k=1900./(1900.-w.z);",
    " vec2 s=centre+w.xy*scale*k; sx=s.x; mp=p; vn=turn(nm); gl_PointSize=size;",
    " gl_Position=vec4(s.x/view.x*2.-1.,1.-s.y/view.y*2.,-w.z/1500.,1.);",
    "}"].join("\n");

  var FS = [
    "precision mediump float; varying vec3 vn, mp; varying float sx;",
    "uniform vec2 sa, sb, sc; uniform float alpha, band, bandW; uniform int mode;",
    "float side(vec2 a, vec2 b){return (b.x-a.x)*(mp.y-a.y)-(b.y-a.y)*(mp.x-a.x);}",
    "void main(){",
    " float glow=max(0.,1.-abs(sx-band)/bandW); vec3 cyan=vec3(.208,.816,.878);",
    " if(mode==1){gl_FragColor=vec4(mix(vec3(.82,.84,.86),cyan,glow),alpha*(1.+glow*4.));return;}",
    " vec3 N=normalize(vn); if(N.z<0.) N=-N;",
    " float d1=side(sa,sb),d2=side(sb,sc),d3=side(sc,sa);",
    " bool fold=(d1>=0.&&d2>=0.&&d3>=0.)||(d1<=0.&&d2<=0.&&d3<=0.);",
    " vec3 key=normalize(vec3(-.55,-.7,.55)), fill=normalize(vec3(.8,.15,.4));",
    " float diff=max(dot(N,key),0.), spec=pow(max(dot(reflect(-key,N),vec3(0,0,1)),0.),22.);",
    " float env=smoothstep(-.9,.9,-N.y*.8-N.x*.5);",
    " float grad=clamp(.6-(mp.x+mp.y*1.6)/900.,0.,1.);",
    " vec3 col=mix(vec3(.23,.25,.27),vec3(.83,.85,.87),grad*.75+env*.25)*(.5+.6*diff)+spec*.35;",
    " col+=pow(1.-N.z,2.)*max(dot(N,fill),0.)*.5;",
    " if(fold) col*=.27;",
    " gl_FragColor=vec4(col+cyan*glow*.35,alpha);",
    "}"].join("\n");

  function create(canvas) {
    var gl = canvas.getContext("webgl", { antialias: true, alpha: true, premultipliedAlpha: false });
    var view = { w: 0, h: 0 }, U = {}, ebo = {};

    function fit() {
      var r = canvas.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(r.width * d); canvas.height = Math.round(r.height * d);
      view.w = r.width; view.h = r.height; view.d = d;
      if (gl) gl.viewport(0, 0, canvas.width, canvas.height);
    }
    fit();
    if (!gl) {
      // No WebGL: show the flat mark in the same place.
      return { view: view, fit: fit, draw: function (o) {
        var c = canvas.getContext("2d"), s = o.width / 900;
        c.setTransform(view.d, 0, 0, view.d, 0, 0);
        c.clearRect(0, 0, view.w, view.h);
        c.globalAlpha = o.assemble; c.fillStyle = "#8b9096";
        H.parts.forEach(function (p) {
          c.beginPath();
          p.forEach(function (q, k) { c[k ? "lineTo" : "moveTo"](o.x + (q[0] - 512) * s, o.y + (q[1] - 505) * s); });
          c.fill();
        });
      } };
    }

    function shader(type, code) {
      var s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); return s;
    }
    var prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog); gl.useProgram(prog);
    [["p", pos, 3], ["nm", nrm, 3], ["src", src, 4]].forEach(function (at) {
      var buf = gl.createBuffer(), loc = gl.getAttribLocation(prog, at[0]);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(at[1]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, at[2], gl.FLOAT, false, 0, 0);
    });
    [["tri", tri], ["wire", wire], ["rim", rimLine]].forEach(function (e) {
      ebo[e[0]] = { buf: gl.createBuffer(), count: e[1].length };
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo[e[0]].buf);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(e[1]), gl.STATIC_DRAW);
    });
    ["view", "centre", "scale", "yaw", "pitch", "assemble", "size", "sa", "sb", "sc", "alpha", "band", "bandW", "mode"].forEach(function (u) {
      U[u] = gl.getUniformLocation(prog, u);
    });
    gl.uniform2fv(U.sa, H.shade[0]); gl.uniform2fv(U.sb, H.shade[1]); gl.uniform2fv(U.sc, H.shade[2]);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthFunc(gl.LEQUAL);

    function elements(name, mode, alpha) {
      gl.uniform1i(U.mode, name === "tri" ? 0 : 1);
      gl.uniform1f(U.alpha, alpha);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo[name].buf);
      gl.drawElements(mode, ebo[name].count, gl.UNSIGNED_SHORT, 0);
    }

    /* o: x, y (centre), width, yaw, pitch, assemble 0..1, faces 0..1, scan 0..1 or -1 */
    function draw(o) {
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform2f(U.view, view.w, view.h);
      gl.uniform2f(U.centre, o.x, o.y);
      gl.uniform1f(U.scale, o.width / 900);
      gl.uniform1f(U.yaw, o.yaw); gl.uniform1f(U.pitch, o.pitch);
      gl.uniform1f(U.assemble, o.assemble);
      gl.uniform1f(U.size, 2 * view.d);
      gl.uniform1f(U.band, o.scan >= 0 ? o.x + (o.scan - .5) * o.width * 1.5 : -1e5);
      gl.uniform1f(U.bandW, o.width * .07);
      if (o.faces > 0) {
        gl.enable(gl.DEPTH_TEST);
        elements("tri", gl.TRIANGLES, o.faces);
        gl.disable(gl.DEPTH_TEST);
      }
      var loose = 1 - o.faces;
      elements("wire", gl.LINES, (.04 + .2 * loose) * Math.pow(clamp(o.assemble), 2));
      elements("rim", gl.LINES, .3 * clamp(o.assemble * 1.4 - .4));
      if (loose > .02) {
        gl.uniform1i(U.mode, 1);
        gl.uniform1f(U.alpha, .7 * loose);
        gl.drawArrays(gl.POINTS, 0, n);
      }
    }
    return { view: view, fit: fit, draw: draw };
  }

  /* Where the object rests inside the hero: clear of the headline on wide screens. */
  function heroPose(w, h) {
    if (w < 900) return { x: w * .52, y: Math.max(h * .31, 170 + w * .22), width: Math.min(w * .98, h * .72) };
    return { x: w * .752, y: h * .292, width: Math.min(w * .455, h * .86) };
  }

  window.Mesh = { create: create, heroPose: heroPose, clamp: clamp, ease: ease };
})();
