// 3D defence globe: a perspective-projected sphere drawn on a 2D canvas, no library, works offline.
// The lab's services sit on the sphere inside the signed-contract shield. Mint packets are normal traffic;
// window.Globe.attack(host) fires a red packet that shatters on the shield (called on real BLOCKED events).
(() => {
  const canvas = document.getElementById("globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");
  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Colours come from the CSS tokens (tokens.css), converted to "r,g,b" for canvas alpha.
  const css = getComputedStyle(document.documentElement);
  const rgb = (name, fallback) => {
    const hex = css.getPropertyValue(name).trim().replace("#", "");
    return /^[0-9a-f]{6}$/i.test(hex) ? [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(",") : fallback;
  };
  const MINT = rgb("--color-mint", "61,245,181"), RED = rgb("--color-bad", "255,122,112"), AMBER = rgb("--color-wait", "255,181,71");
  const INDIGO = rgb("--color-accent", "111,0,255"), WHITE = rgb("--color-white", "255,255,255"), ONYX = rgb("--color-onyx", "11,11,15");
  const SHIELD = 1.34, CAM = 3.6;
  let W = 0, H = 0, R = 0, cx = 0, cy = 0, dpr = 1;
  let spin = 0, tiltX = -0.38, tiltTarget = -0.38, yawOffset = 0, yawTarget = 0;
  let running = false, visible = true, last = 0, nextAmbient = 0;

  // Evenly spread points on the sphere (Fibonacci lattice).
  const N = 460;
  const dots = Array.from({ length: N }, (_, i) => {
    const y = 1 - (i / (N - 1)) * 2, r = Math.sqrt(1 - y * y), th = i * 2.399963;
    return [Math.cos(th) * r, y, Math.sin(th) * r];
  });
  const fromLatLon = (lat, lon) => [Math.cos(lat) * Math.cos(lon), Math.sin(lat), Math.cos(lat) * Math.sin(lon)];
  const nodes = {
    "lab-postgres": { v: fromLatLon(0.32, 0.5), label: "Postgres", bad: false, pulse: 0, tone: MINT },
    "lab-webapp": { v: fromLatLon(-0.28, 2.55), label: "Web app", bad: false, pulse: 0, tone: MINT },
    "lab-nginx": { v: fromLatLon(0.62, 4.35), label: "Nginx", bad: false, pulse: 0, tone: MINT },
  };
  const packets = [], sparks = [];

  function rotate([x, y, z]) {
    const a = spin + yawOffset, c = Math.cos(a), s = Math.sin(a);
    const X = x * c + z * s, Z0 = -x * s + z * c;
    const ct = Math.cos(tiltX), st = Math.sin(tiltX);
    return [X, y * ct - Z0 * st, y * st + Z0 * ct];
  }
  function project([x, y, z]) {
    const p = CAM / (CAM - z);
    return [cx + x * R * p, cy - y * R * p, p, z];
  }
  const norm = ([x, y, z]) => { const l = Math.hypot(x, y, z) || 1; return [x / l, y / l, z / l]; };
  const scale = ([x, y, z], k) => [x * k, y * k, z * k];

  function resize() {
    const box = canvas.getBoundingClientRect();
    dpr = Math.min(2, devicePixelRatio || 1);
    W = box.width; H = box.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    R = Math.min(W, H) * 0.33; cx = W / 2; cy = H * 0.47;
    if (!running) draw();
  }

  function spawn(kind, host) {
    const target = nodes[host] || nodes[Object.keys(nodes)[Math.floor(Math.random() * 3)]];
    const a = Math.random() * Math.PI * 2, b = (Math.random() - 0.5) * 1.6;
    packets.push({ from: norm(fromLatLon(b, a)), to: target.v, node: target, t: 0, speed: kind === "ok" ? 0.32 + Math.random() * 0.2 : 0.42, kind });
  }

  function burst(pos, rgb, count = 26) {
    for (let i = 0; i < count; i++) {
      const v = norm([Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5]);
      sparks.push({ p: pos.slice(), v: scale(v, 0.4 + Math.random() * 0.9), life: 1, rgb });
    }
  }

  function circle(points, rgb, width, alphaFront, alphaBack) {
    // Draw a 3D curve, fading the part behind the sphere.
    for (let i = 1; i < points.length; i++) {
      const a = project(rotate(points[i - 1])), b = project(rotate(points[i]));
      const front = (a[3] + b[3]) / 2 > -0.05;
      ctx.strokeStyle = `rgba(${rgb},${front ? alphaFront : alphaBack})`;
      ctx.lineWidth = width;
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    }
  }
  const ring = (fn, n = 72) => Array.from({ length: n + 1 }, (_, i) => fn((i / n) * Math.PI * 2));

  function draw(dt = 0) {
    ctx.clearRect(0, 0, W, H);

    // Atmosphere and sphere body.
    const glow = ctx.createRadialGradient(cx, cy, R * 0.6, cx, cy, R * 1.65);
    glow.addColorStop(0, `rgba(${INDIGO},0.35)`); glow.addColorStop(1, `rgba(${INDIGO},0)`);
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, R * 1.65, 0, Math.PI * 2); ctx.fill();
    const body = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R * 1.05);
    body.addColorStop(0, `rgba(${INDIGO},0.75)`); body.addColorStop(0.55, `rgba(${INDIGO},0.22)`); body.addColorStop(1, `rgba(${ONYX},1)`);
    ctx.fillStyle = body; ctx.beginPath(); ctx.arc(cx, cy, R * 1.02, 0, Math.PI * 2); ctx.fill();

    // Latitude and longitude lines.
    [-0.6, 0, 0.6].forEach((lat) => circle(ring((t) => fromLatLon(lat, t)), WHITE, 1, 0.14, 0.04));
    [0, 1.05, 2.1].forEach((lon) => circle(ring((t) => [Math.cos(t) * Math.cos(lon), Math.sin(t), Math.cos(t) * Math.sin(lon)]), WHITE, 1, 0.1, 0.03));

    // Dots: behind ones dim, front ones bright and larger.
    for (const d of dots) {
      const [x, y, p, z] = project(rotate(d));
      const front = z > 0;
      ctx.fillStyle = front ? `rgba(${MINT},${0.25 + z * 0.6})` : `rgba(${WHITE},0.07)`;
      const s = front ? 1.1 + z * 1.3 : 0.9;
      ctx.fillRect(x - s / 2, y - s / 2, s, s);
    }

    // Shield: a tilted orbit with a travelling dash, plus a faint sphere shell.
    ctx.strokeStyle = `rgba(${MINT},0.14)`; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(cx, cy, R * SHIELD * (CAM / CAM), 0, Math.PI * 2); ctx.stroke();
    const orbit = ring((t) => scale([Math.cos(t), Math.sin(t) * 0.18, Math.sin(t)], SHIELD), 96);
    ctx.save(); ctx.setLineDash([10, 8]); ctx.lineDashOffset = -spin * 260;
    circle(orbit, MINT, 2, 0.75, 0.18);
    ctx.restore();

    // Packets travelling in from outside toward a service.
    for (let i = packets.length - 1; i >= 0; i--) {
      const k = packets[i];
      k.t += dt * k.speed;
      const radius = 2.1 - 1.1 * k.t;
      const dir = norm([k.from[0] + (k.to[0] - k.from[0]) * k.t, k.from[1] + (k.to[1] - k.from[1]) * k.t, k.from[2] + (k.to[2] - k.from[2]) * k.t]);
      const pos = scale(dir, radius);
      if (k.kind === "attack" && radius <= SHIELD) {
        burst(pos, RED, 34);
        k.node.pulse = 1; k.node.tone = RED;
        packets.splice(i, 1);
        continue;
      }
      if (radius <= 1.02) { k.node.pulse = Math.max(k.node.pulse, 0.5); if (k.kind !== "ok") k.node.tone = AMBER; packets.splice(i, 1); continue; }
      const [x, y, p, z] = project(rotate(pos));
      const rgb = k.kind === "attack" ? RED : k.kind === "wait" ? AMBER : MINT;
      const tail = project(rotate(scale(dir, radius + 0.18)));
      const grad = ctx.createLinearGradient(tail[0], tail[1], x, y);
      grad.addColorStop(0, `rgba(${rgb},0)`); grad.addColorStop(1, `rgba(${rgb},${z > -0.3 ? 0.95 : 0.3})`);
      ctx.strokeStyle = grad; ctx.lineWidth = k.kind === "attack" ? 3 : 2;
      ctx.beginPath(); ctx.moveTo(tail[0], tail[1]); ctx.lineTo(x, y); ctx.stroke();
      ctx.fillStyle = `rgba(${rgb},1)`; ctx.beginPath(); ctx.arc(x, y, (k.kind === "attack" ? 3.4 : 2.2) * p, 0, Math.PI * 2); ctx.fill();
    }

    // Shatter particles.
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i];
      s.life -= dt * 1.4;
      if (s.life <= 0) { sparks.splice(i, 1); continue; }
      s.p = [s.p[0] + s.v[0] * dt, s.p[1] + s.v[1] * dt, s.p[2] + s.v[2] * dt];
      const [x, y, p] = project(rotate(s.p));
      ctx.fillStyle = `rgba(${s.rgb},${s.life})`;
      ctx.fillRect(x - 1.6 * p, y - 1.6 * p, 3.2 * p, 3.2 * p);
    }

    // Services with labels; a broken one glows red, an event pulses a ring.
    for (const [, n] of Object.entries(nodes)) {
      const [x, y, p, z] = project(rotate(n.v));
      const rgb = n.bad ? RED : n.tone;
      const a = z > -0.1 ? 1 : 0.35;
      if (n.pulse > 0) {
        n.pulse = Math.max(0, n.pulse - dt * 0.6);
        ctx.strokeStyle = `rgba(${rgb},${n.pulse * a})`; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(x, y, (8 + (1 - n.pulse) * 26) * p, 0, Math.PI * 2); ctx.stroke();
      } else if (!n.bad) n.tone = MINT;
      const halo = ctx.createRadialGradient(x, y, 0, x, y, 16 * p);
      halo.addColorStop(0, `rgba(${rgb},${0.65 * a})`); halo.addColorStop(1, `rgba(${rgb},0)`);
      ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(x, y, 16 * p, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = `rgba(${rgb},${a})`; ctx.beginPath(); ctx.arc(x, y, 5 * p, 0, Math.PI * 2); ctx.fill();
      if (z > -0.15) {
        ctx.font = "800 12px Segoe UI, system-ui, sans-serif";
        const text = n.bad ? `${n.label} · alert` : n.label, w = ctx.measureText(text).width + 14;
        const lx = x + 10 + w > W - 4 ? x - 10 - w : x + 10;  // flip left when the label would leave the canvas
        ctx.fillStyle = `rgba(${ONYX},${0.8 * a})`;
        ctx.beginPath(); ctx.roundRect ? ctx.roundRect(lx, y - 22, w, 20, 10) : ctx.rect(lx, y - 22, w, 20); ctx.fill();
        ctx.fillStyle = `rgba(${WHITE},${a})`; ctx.fillText(text, lx + 7, y - 8);
      }
    }
  }

  function frame(t) {
    if (!running) return;
    const dt = Math.min(0.05, (t - (last || t)) / 1000);
    last = t;
    spin += dt * 0.22;
    tiltX += (tiltTarget - tiltX) * Math.min(1, dt * 4);
    yawOffset += (yawTarget - yawOffset) * Math.min(1, dt * 4);
    if (t > nextAmbient) { spawn("ok"); nextAmbient = t + 650 + Math.random() * 700; }
    draw(dt);
    requestAnimationFrame(frame);
  }
  function setRunning(on) {
    const want = on && visible && !document.hidden && !REDUCED;
    if (want === running) return;
    running = want; last = 0;
    if (running) requestAnimationFrame(frame);
  }

  canvas.addEventListener("pointermove", (e) => {
    const b = canvas.getBoundingClientRect();
    yawTarget = ((e.clientX - b.left) / b.width - 0.5) * 0.9;
    tiltTarget = -0.38 + ((e.clientY - b.top) / b.height - 0.5) * 0.6;
  });
  canvas.addEventListener("pointerleave", () => { yawTarget = 0; tiltTarget = -0.38; });
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; setRunning(true); }).observe(canvas);
  document.addEventListener("visibilitychange", () => setRunning(true));
  resize();
  setRunning(true);

  window.Globe = {
    setLab(badHosts) { for (const [h, n] of Object.entries(nodes)) n.bad = !!badHosts[h]; if (!running) draw(); },
    attack(host) { spawn("attack", host); if (REDUCED) { const n = nodes[host]; if (n) { n.pulse = 1; n.tone = RED; } draw(); } },
    wait(host) { spawn("wait", host); },
    fixed(host) { const n = nodes[host]; if (n) { n.pulse = 1; n.tone = MINT; burst(scale(n.v, 1.05), MINT, 18); } },
  };
})();
