// Living aurora behind the dashboard (motion-background recipe: fbm noise shader on a full-screen quad).
// Colours come from CSS custom properties, so light and dark themes each get their own palette.
// Backdrop.mood({ waiting, attack }) tints it from real state: amber while an approval waits, a red flare when an attack is held.
(() => {
  const canvas = document.getElementById("backdrop");
  const gl = canvas?.getContext("webgl", { antialias: false, premultipliedAlpha: false });
  if (!gl) { window.Backdrop = { mood() {} }; return; }

  const VERT = "attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }";
  const FRAG = `precision mediump float;
uniform float t; uniform vec2 res; uniform vec3 ground, a, b, c, warm, alarm; uniform float waiting, flare, strength;
float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f);
  return mix(mix(h(i), h(i+vec2(1,0)), u.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), u.x), u.y); }
float fbm(vec2 p){ float v = 0.0, s = 0.5; for (int i = 0; i < 5; i++) { v += s*n(p); p = p*2.03 + 7.1; s *= 0.5; } return v; }
void main(){
  vec2 uv = gl_FragCoord.xy / res; vec2 q = uv * vec2(res.x/res.y, 1.0) * 1.6;
  vec2 w = vec2(fbm(q + t*0.035), fbm(q + vec2(3.2, 1.7) - t*0.03));          // domain warp: slow flowing ribbons
  float f1 = fbm(q + 2.2*w), f2 = fbm(q*1.3 - 1.8*w + 4.0), f3 = fbm(q*0.8 + w.yx + 9.0);
  vec3 col = ground;
  col = mix(col, a, smoothstep(0.45, 0.85, f1) * 0.85 * strength);
  col = mix(col, b, smoothstep(0.50, 0.90, f2) * 0.75 * strength);
  col = mix(col, c, smoothstep(0.55, 0.95, f3) * 0.65 * strength);
  col = mix(col, warm, waiting * smoothstep(0.35, 1.0, uv.y + 0.4*f1 - 0.2) * 0.45);   // approval waiting: warm glow from the top
  col = mix(col, alarm, flare * smoothstep(0.3, 1.0, f2 + 0.6*(1.0 - uv.x)) * 0.55);  // attack held: red flare that fades
  col += (h(gl_FragCoord.xy + fract(t)) - 0.5) * 0.018;                                // film grain, kills gradient banding
  gl_FragColor = vec4(col, 1.0);
}`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const prog = gl.createProgram();
  gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FRAG));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { window.Backdrop = { mood() {} }; return; }
  gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const U = Object.fromEntries(["t", "res", "ground", "a", "b", "c", "warm", "alarm", "waiting", "flare", "strength"].map((k) => [k, gl.getUniformLocation(prog, k)]));

  function palette() {   // re-read on theme change; light-dark() tokens resolve through a probe element
    const probe = document.createElement("i"); document.body.append(probe);
    const read = (v) => { probe.style.color = `var(${v})`; const [r, g, b] = getComputedStyle(probe).color.match(/\d+/g).map(Number); return [r / 255, g / 255, b / 255]; };
    const p = { ground: read("--bg-ground"), a: read("--bg-a"), b: read("--bg-b"), c: read("--bg-c"), warm: read("--bg-warm"), alarm: read("--bg-alarm") };
    probe.remove();
    Object.entries(p).forEach(([k, v]) => gl.uniform3fv(U[k], v));
    gl.uniform1f(U.strength, parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--bg-strength")) || 1);
  }

  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let waiting = 0, waitingTo = 0, flare = 0, t0 = performance.now(), last = 0;
  function size() {
    const dpr = Math.min(devicePixelRatio || 1, 1.5) * 0.5;   // the field is soft: half resolution looks identical and costs a quarter
    canvas.width = Math.max(1, innerWidth * dpr | 0); canvas.height = Math.max(1, innerHeight * dpr | 0);
    gl.viewport(0, 0, canvas.width, canvas.height); gl.uniform2f(U.res, canvas.width, canvas.height);
  }
  function draw(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    waiting += (waitingTo - waiting) * Math.min(1, dt * 1.5);
    flare = Math.max(0, flare - dt * 0.25);
    gl.uniform1f(U.t, REDUCED ? 12 : (now - t0) / 1000);
    gl.uniform1f(U.waiting, waiting); gl.uniform1f(U.flare, flare);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function loop(now) { if (!document.hidden) draw(now); if (!REDUCED || flare > 0 || Math.abs(waiting - waitingTo) > 0.01) requestAnimationFrame(loop); else running = false; }
  let running = false;
  const kick = () => { if (!running) { running = true; last = performance.now(); requestAnimationFrame(loop); } };

  addEventListener("resize", () => { size(); kick(); });
  new MutationObserver(() => { palette(); kick(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { palette(); kick(); });
  size(); palette(); kick();

  window.Backdrop = {
    mood({ waiting: w = waitingTo > 0.5, attack = false } = {}) { waitingTo = w ? 1 : 0; if (attack) flare = 1; kick(); },
  };
})();
