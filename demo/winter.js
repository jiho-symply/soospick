() => {
  // Winter night background: snowy village, trees, falling snow, Santa and Rudolph flying by.
  // Drawn once behind the Gradio app; purely decorative (aria-hidden, no pointer events).
  if (document.getElementById("winter-scene")) return;

  // The panels are styled light, so keep Gradio's light theme whatever the viewer's OS uses.
  const unDark = () => {
    document.body.classList.remove("dark");
    document.documentElement.classList.remove("dark");
    document.querySelectorAll("gradio-app.dark, .gradio-container.dark").forEach(e => e.classList.remove("dark"));
  };
  unDark();
  new MutationObserver(unDark).observe(document.body, { attributes: true, attributeFilter: ["class"] });

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const W = 1600;

  // Fixed seed so the village looks the same on every visit.
  let seed = 20261225;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const r = (a, b) => a + rand() * (b - a);
  const n = v => v.toFixed(1);

  const stars = Array.from({ length: 110 }, () =>
    `<circle class="w-star" cx="${n(r(0, W))}" cy="${n(r(0, 470))}" r="${n(r(0.6, 1.9))}" style="animation-delay:${n(r(0, 4))}s"/>`
  ).join("");

  // Pine tree: x = centre, y = ground, s = scale (about 130*s tall).
  function tree(x, y, s, shade = "#1f4d3c", lights = false) {
    let g = `<rect x="${n(x - 5 * s)}" y="${n(y - 16 * s)}" width="${n(10 * s)}" height="${n(16 * s)}" fill="#4a3426"/>`;
    const tiers = [[44, 72, 12], [35, 102, 46], [25, 132, 80]]; // half width, apex, base (in s units)
    for (const [w, top, bot] of tiers) {
      const yb = y - bot * s, ya = y - top * s;
      g += `<path d="M${n(x - w * s)} ${n(yb)} L${n(x)} ${n(ya)} L${n(x + w * s)} ${n(yb)} Z" fill="${shade}"/>`;
      const yc = ya + (yb - ya) * 0.5, hw = w * s * 0.5;
      g += `<path d="M${n(x - hw)} ${n(yc)} L${n(x)} ${n(ya)} L${n(x + hw)} ${n(yc)} ` +
           `Q${n(x + hw / 2)} ${n(yc + 7 * s)} ${n(x)} ${n(yc)} Q${n(x - hw / 2)} ${n(yc + 7 * s)} ${n(x - hw)} ${n(yc)} Z" fill="#f2f7ff"/>`;
      // a little snow along the bottom edge of the tier
      g += `<path d="M${n(x - w * s)} ${n(yb)} Q${n(x)} ${n(yb + 5 * s)} ${n(x + w * s)} ${n(yb)}" stroke="#e8f0fb" stroke-width="${n(2.2 * s)}" fill="none" stroke-linecap="round"/>`;
    }
    if (lights) {
      const colors = ["#ff5252", "#ffd740", "#40c4ff", "#69f0ae", "#ff80ab"];
      for (let i = 0; i < 26; i++) {
        const f = r(0.12, 0.95), hy = y - (16 + f * 110) * s, half = (1 - f) * 40 * s * r(0.2, 0.85);
        const cx = x + (rand() < 0.5 ? -half : half);
        g += `<circle class="w-light" cx="${n(cx)}" cy="${n(hy)}" r="${n(2.4 * s)}" fill="${colors[i % colors.length]}" style="animation-delay:${n(r(0, 1.5))}s" filter="url(#w-glow)"/>`;
      }
      const ty = y - 136 * s;
      const pts = Array.from({ length: 10 }, (_, k) => {
        const a = -Math.PI / 2 + k * Math.PI / 5, rr = (k % 2 ? 4.5 : 11) * s;
        return `${n(x + rr * Math.cos(a))},${n(ty + rr * Math.sin(a))}`;
      }).join(" ");
      g += `<polygon class="w-topstar" points="${pts}" fill="#ffd54f" filter="url(#w-glow)"/>`;
    }
    return g;
  }

  // House: x = left, y = ground, w/h = wall size.
  function house(x, y, w, h, wall) {
    const rh = h * 0.62, top = y - h, cxm = x + w * 0.68, cw = w * 0.13;
    let g = "";
    for (let i = 0; i < 3; i++) {
      g += `<circle class="w-smoke" cx="${n(cxm + cw / 2)}" cy="${n(top - rh * 0.78)}" r="6" style="animation-delay:${n(i * 1.4)}s"/>`;
    }
    g += `<rect x="${n(cxm)}" y="${n(top - rh * 0.78)}" width="${n(cw)}" height="${n(rh * 0.6)}" fill="#6d4c41"/>`;
    g += `<rect x="${n(cxm - 2)}" y="${n(top - rh * 0.78 - 4)}" width="${n(cw + 4)}" height="6" rx="3" fill="#f4f8ff"/>`;
    g += `<rect x="${n(x)}" y="${n(top)}" width="${n(w)}" height="${n(h)}" fill="${wall}"/>`;
    g += `<path d="M${n(x - 9)} ${n(top + 1)} L${n(x + w / 2)} ${n(top - rh)} L${n(x + w + 9)} ${n(top + 1)} Z" fill="#5b3b30"/>`;
    const sy = top - rh * 0.22, shw = (w / 2 + 11) * 0.8;
    g += `<path d="M${n(x + w / 2 - shw)} ${n(sy)} L${n(x + w / 2)} ${n(top - rh - 5)} L${n(x + w / 2 + shw)} ${n(sy)} ` +
         `Q${n(x + w / 2 + shw / 2)} ${n(sy + 8)} ${n(x + w / 2)} ${n(sy + 1)} Q${n(x + w / 2 - shw / 2)} ${n(sy + 8)} ${n(x + w / 2 - shw)} ${n(sy)} Z" fill="#f4f8ff"/>`;
    const ww = w * 0.2, wh = h * 0.28, wy = top + h * 0.22;
    for (const wx of [x + w * 0.14, x + w * 0.66]) {
      g += `<rect class="w-window" x="${n(wx)}" y="${n(wy)}" width="${n(ww)}" height="${n(wh)}" fill="#ffd36b" filter="url(#w-glow)" style="animation-delay:${n(r(0, 4))}s"/>`;
      g += `<path d="M${n(wx + ww / 2)} ${n(wy)} v${n(wh)} M${n(wx)} ${n(wy + wh / 2)} h${n(ww)}" stroke="#8a5a36" stroke-width="1.6"/>`;
    }
    g += `<rect x="${n(x + w * 0.42)}" y="${n(y - h * 0.42)}" width="${n(w * 0.16)}" height="${n(h * 0.42)}" fill="#4e342e"/>`;
    g += `<rect x="${n(x - 3)}" y="${n(y - 4)}" width="${n(w + 6)}" height="7" rx="3.5" fill="#f4f8ff"/>`;
    return g;
  }

  function church(x, y) {
    let g = `<rect x="${x}" y="${y - 120}" width="34" height="120" fill="#9c7b6b"/>`;
    g += `<path d="M${x - 6} ${y - 120} L${x + 17} ${y - 178} L${x + 40} ${y - 120} Z" fill="#5b3b30"/>`;
    g += `<path d="M${x - 2} ${y - 128} L${x + 17} ${y - 180} L${x + 36} ${y - 128} Q${x + 17} ${y - 120} ${x - 2} ${y - 128} Z" fill="#f4f8ff"/>`;
    g += `<path d="M${x + 17} ${y - 196} v22 M${x + 10} ${y - 188} h14" stroke="#ffd54f" stroke-width="3"/>`;
    g += `<path class="w-window" d="M${x + 10} ${y - 70} v-18 a7 7 0 0 1 14 0 v18 Z" fill="#ffd36b" filter="url(#w-glow)"/>`;
    g += `<rect x="${x + 34}" y="${y - 70}" width="70" height="70" fill="#a98676"/>`;
    g += `<path d="M${x + 28} ${y - 68} L${x + 70} ${y - 104} L${x + 110} ${y - 68} Z" fill="#5b3b30"/>`;
    g += `<path d="M${x + 30} ${y - 74} L${x + 70} ${y - 106} L${x + 108} ${y - 74} Q${x + 70} ${y - 64} ${x + 30} ${y - 74} Z" fill="#f4f8ff"/>`;
    for (const wx of [x + 48, x + 80]) {
      g += `<path class="w-window" d="M${wx} ${y - 22} v-22 a6 6 0 0 1 12 0 v22 Z" fill="#ffd36b" filter="url(#w-glow)" style="animation-delay:${n(r(0, 3))}s"/>`;
    }
    g += `<rect x="${x - 3}" y="${y - 4}" width="110" height="7" rx="3.5" fill="#f4f8ff"/>`;
    return g;
  }

  // Reindeer facing right, origin at body centre.
  function deer(x, y, rudolph = false) {
    const fur = rudolph ? "#a0673a" : "#8b5a2b";
    return `<g transform="translate(${x} ${y})">
      <g class="w-legs"><path d="M-15 5 L-23 19 M-9 6 L-13 21 M10 5 L19 17 M15 4 L27 12" stroke="#5d3a1e" stroke-width="3.2" stroke-linecap="round"/></g>
      <path d="M-20 -3 q-7 -5 -9 1 q4 3 9 2 Z" fill="#f3ece2"/>
      <ellipse cx="0" cy="0" rx="20" ry="9" fill="${fur}"/>
      <ellipse cx="2" cy="4" rx="13" ry="4" fill="#c79a6b"/>
      <path d="M11 -6 L21 -7 L29 -17 L22 -22 Z" fill="${fur}"/>
      <ellipse cx="27" cy="-20" rx="8" ry="6" fill="${fur}"/>
      <ellipse cx="34" cy="-18" rx="4.5" ry="3.2" fill="#7a4a22"/>
      <path d="M23 -25 l-5 -11 m2.5 5 l-7 -2 M28 -25 l2 -12 m-1 6 l7 -3" stroke="#e2c497" stroke-width="2.2" fill="none" stroke-linecap="round"/>
      <ellipse cx="21" cy="-24" rx="2.4" ry="4" transform="rotate(-35 21 -24)" fill="${fur}"/>
      <circle cx="28.5" cy="-21.5" r="1.3" fill="#1b1b1b"/>
      <path d="M8 -8 q4 9 0 17" stroke="#c62828" stroke-width="3" fill="none"/>
      <circle cx="8.5" cy="9" r="2" fill="#ffd54f"/>
      ${rudolph ? `<circle class="w-nose" cx="38.5" cy="-18" r="4.2" fill="#ff1f1f" filter="url(#w-glow-red)"/><circle cx="38.5" cy="-18" r="2.8" fill="#ff4d4d"/>` : `<circle cx="38" cy="-18" r="2" fill="#3b2412"/>`}
    </g>`;
  }

  function sleigh() {
    return `<g>
      <path d="M-14 22 Q55 34 112 20 Q126 15 120 4" stroke="#e8c15a" stroke-width="3.2" fill="none" stroke-linecap="round"/>
      <path d="M14 12 v9 M52 12 v13 M88 12 v10" stroke="#e8c15a" stroke-width="2.4"/>
      <path d="M8 -36 q-10 -24 12 -34 q20 3 16 32 Z" fill="#8d6e4c"/>
      <rect x="12" y="-52" width="10" height="9" fill="#43a047"/><rect x="21" y="-58" width="9" height="12" fill="#1e88e5"/>
      <path d="M12 -48 h10 M17 -52 v9" stroke="#ffd54f" stroke-width="1.5"/>
      <circle cx="64" cy="-24" r="14" fill="#d32f2f"/>
      <path d="M54 -20 h20" stroke="#3e2723" stroke-width="3"/>
      <path d="M72 -26 q16 -2 24 6" stroke="#d32f2f" stroke-width="6" stroke-linecap="round" fill="none"/>
      <circle cx="97" cy="-19" r="3.4" fill="#f5cba7"/>
      <path d="M97 -19 Q150 -30 165 -14" stroke="#e8c15a" stroke-width="1.2" fill="none"/>
      <circle cx="67" cy="-43" r="7.5" fill="#f5cba7"/>
      <path d="M59 -42 q8 18 17 0 q-3 4 -8 4 q-6 0 -9 -4 Z" fill="#fafafa"/>
      <path d="M59 -46 q3 -14 16 -8 q6 3 9 10 Z" fill="#d32f2f"/>
      <path d="M58.5 -46 h17" stroke="#fafafa" stroke-width="3.4" stroke-linecap="round"/>
      <circle cx="85" cy="-38" r="3.2" fill="#fafafa"/>
      <circle cx="70" cy="-44" r="1.1" fill="#1b1b1b"/>
      <path d="M-4 -12 Q-10 -30 6 -28 L94 -12 Q108 -12 108 2 L103 12 L6 12 Q-8 12 -8 0 Z" fill="#c62828"/>
      <path d="M2 -1 H100" stroke="#ffd54f" stroke-width="2.4"/>
      <path d="M-4 -12 Q-10 -30 6 -28" stroke="#ffd54f" stroke-width="2.4" fill="none"/>
    </g>`;
  }

  const sparkle = Array.from({ length: 9 }, (_, i) =>
    `<circle class="w-trail" cx="${-20 - i * 18}" cy="${12 + Math.sin(i) * 6}" r="${n(2.2 - i * 0.18)}" style="animation-delay:${n(i * 0.12)}s"/>`
  ).join("");
  const santa = `<g class="w-santa"><g class="w-bob"><g transform="scale(0.95)">
      ${sparkle}
      ${sleigh()}
      <path d="M100 -18 L175 -8 L235 -14 L295 -8 L355 -14" stroke="#e8c15a" stroke-width="1.2" fill="none"/>
      ${deer(180, -2)}${deer(240, -8)}${deer(300, -2)}${deer(362, -8, true)}
    </g></g></g>`;

  const farTrees = Array.from({ length: 34 }, (_, i) => {
    const x = 20 + i * 47 + r(-12, 12);
    const y = 612 + Math.sin(x / 210) * 14 + r(-4, 6);
    return tree(x, y, r(0.22, 0.36), "#2f5470");
  }).join("");

  const village = [
    house(205, 732, 78, 54, "#a35d45"),
    house(318, 728, 64, 46, "#7d8fb3"),
    house(430, 734, 86, 58, "#c28a52"),
    church(545, 734),
    tree(800, 744, 1.15, "#1d5a3f", true),
    house(935, 732, 74, 52, "#8f5d7b"),
    house(1045, 728, 66, 48, "#a35d45"),
    house(1160, 734, 90, 60, "#6f8f6b"),
    house(1285, 730, 70, 50, "#c28a52"),
  ].join("");

  const nearTrees = [
    tree(70, 872, 1.75), tree(185, 858, 1.15, "#245b45"), tree(1395, 860, 1.1, "#245b45"), tree(1520, 876, 1.85),
    tree(640, 846, 0.7, "#245b45"), tree(1010, 850, 0.8),
  ].join("");

  const svg = `<svg viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="w-sky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#071230"/><stop offset=".45" stop-color="#152b5c"/>
        <stop offset=".75" stop-color="#36578f"/><stop offset="1" stop-color="#7f9fcb"/>
      </linearGradient>
      <radialGradient id="w-moonglow"><stop offset="0" stop-color="#fff7d6" stop-opacity=".55"/><stop offset="1" stop-color="#fff7d6" stop-opacity="0"/></radialGradient>
      <linearGradient id="w-hill1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9d9ee"/><stop offset="1" stop-color="#9fb6d6"/></linearGradient>
      <linearGradient id="w-hill2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef4fc"/><stop offset="1" stop-color="#c8d8ee"/></linearGradient>
      <linearGradient id="w-ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d9e5f4"/></linearGradient>
      <filter id="w-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      <filter id="w-glow-red" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    </defs>
    <rect width="1600" height="900" fill="url(#w-sky)"/>
    ${stars}
    <circle cx="1330" cy="150" r="120" fill="url(#w-moonglow)"/>
    <circle cx="1330" cy="150" r="52" fill="#fdf5d3"/>
    <circle cx="1312" cy="138" r="9" fill="#efe4bb"/><circle cx="1347" cy="168" r="6" fill="#efe4bb"/>
    <path d="M0 640 C 200 588, 380 608, 560 628 S 900 578, 1100 606 S 1420 598, 1600 578 L1600 900 L0 900 Z" fill="url(#w-hill1)"/>
    ${farTrees}
    <path d="M0 728 C 250 694, 520 706, 800 716 S 1300 692, 1600 708 L1600 900 L0 900 Z" fill="url(#w-hill2)"/>
    ${village}
    <path d="M0 815 C 300 780, 600 800, 800 812 S 1300 784, 1600 800 L1600 900 L0 900 Z" fill="url(#w-ground)"/>
    ${nearTrees}
  </svg>`;

  const scene = document.createElement("div");
  scene.id = "winter-scene";
  scene.setAttribute("aria-hidden", "true");
  scene.innerHTML = svg;
  const cv = document.createElement("canvas");
  cv.id = "winter-snow";
  scene.appendChild(cv);
  document.body.prepend(scene);

  // Santa flies in front of the panels along the top band now and then (same coordinates as the scene).
  const sky = document.createElement("div");
  sky.id = "winter-sky";
  sky.setAttribute("aria-hidden", "true");
  // (the glow filter it uses is defined once, in the scene SVG above)
  sky.innerHTML = `<svg viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" xmlns="http://www.w3.org/2000/svg">${santa}</svg>`;
  document.body.appendChild(sky);

  // Falling snow on a canvas above the scene (still behind the app panels).
  const ctx = cv.getContext("2d");
  let flakes = [], w = 0, h = 0, last = 0, t = 0;
  const flake = anywhere => {
    const z = Math.random();
    return { x: Math.random() * w, y: anywhere ? Math.random() * h : -6, r: 0.7 + z * 2.7,
             vy: 0.35 + z * 1.3, a: 0.4 + z * 0.55, sway: 0.3 + Math.random(), ph: Math.random() * 6.283 };
  };
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth; h = window.innerHeight;
    cv.width = w * dpr; cv.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const count = Math.min(320, Math.round(w * h / 6000));
    while (flakes.length < count) flakes.push(flake(true));
    flakes.length = count;
    if (reduce) draw();
  }
  function draw() {
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#ffffff";
    for (const f of flakes) {
      ctx.globalAlpha = f.a;
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, 6.283);
      ctx.fill();
    }
  }
  function frame(ts) {
    const dt = last ? Math.min((ts - last) / 16.7, 3) : 1;
    last = ts; t += dt;
    for (const f of flakes) {
      f.y += f.vy * dt;
      f.x += (Math.sin(t * 0.012 + f.ph) * f.sway * 0.4 + 0.18) * dt;
      if (f.y > h + 6) Object.assign(f, flake(false));
      if (f.x > w + 6) f.x = -6; else if (f.x < -6) f.x = w + 6;
    }
    draw();
    requestAnimationFrame(frame);
  }
  window.addEventListener("resize", resize);
  resize();
  if (!reduce) requestAnimationFrame(frame);
}
