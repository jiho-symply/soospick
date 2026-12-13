() => {
  if (document.getElementById("market-snow")) return;

  // The panels are styled light, so keep Gradio's light theme whatever the viewer's OS uses.
  const unDark = () => {
    document.querySelectorAll("html.dark, body.dark, gradio-app.dark, .gradio-container.dark")
      .forEach(e => e.classList.remove("dark"));
  };
  unDark();
  new MutationObserver(unDark).observe(document.body, { attributes: true, attributeFilter: ["class"] });

  // Keep the opening view at the title, including on short laptop screens.
  if (matchMedia("(pointer: fine)").matches && document.activeElement === document.body) {
    document.querySelector(".prompt-bar textarea")?.focus({preventScroll: true});
  }

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

  // Each sprite keeps its own resolution. The UI and both tabs stay above this layer.
  const village = document.createElement("div");
  village.id = "market-village";
  village.setAttribute("aria-hidden", "true");
  const star = document.createElement("div");
  star.id = "market-tree-star";
  const cast = document.createElement("div");
  cast.id = "market-cast";
  for (const name of ["pochette", "anoko", "kanichan", "kabutomushi", "rakko",
                      "shisa", "momonga", "kurimanju", "main-one", "main-two", "main-three"]) {
    const sprite = document.createElement("i");
    sprite.className = name;
    cast.appendChild(sprite);
  }
  village.append(star, cast);
  document.body.prepend(village);

  // One clock for both tabs. Inactive tabs resume at the current phase without a backlog.
  const sky = document.createElement("div");
  sky.id = "market-sky";
  sky.setAttribute("aria-hidden", "true");
  const flight = document.createElement("div");
  flight.id = "market-flight";
  flight.hidden = true;
  sky.appendChild(flight);
  village.after(sky);
  const firstPass = performance.now() + 1500;
  function fly(ts) {
    const elapsed = ts - firstPass;
    const p = (elapsed % 60000) / 12000;
    const active = elapsed >= 0 && p < 1;
    if (flight.hidden === active) {
      flight.hidden = !active;
    }
    if (!active) return;
    const wave = p * Math.PI * 6;
    const y = 9 * Math.cos(wave);
    // Start just off the left edge and allow the sparkles to clear the right edge.
    flight.style.transform = `translate3d(calc(${100*p}vw + ${160*p-100}%), ${y}%, 0) rotate(${-1.5*Math.sin(wave)}deg)`;
  }

  const cv = document.createElement("canvas");
  cv.id = "market-snow";
  cv.setAttribute("aria-hidden", "true");
  village.after(cv);

  // Snow: white flakes with a faint blue rim so they still show against the pale sky.
  const ctx = cv.getContext("2d");
  let flakes = [], w = 0, h = 0, last = 0, t = 0;
  const flake = anywhere => {
    const z = Math.random();
    return { x: Math.random() * w, y: anywhere ? Math.random() * h : -8, r: 1.2 + z * 3,
             vy: 0.3 + z * 1.1, a: 0.55 + z * 0.4, sway: 0.3 + Math.random(), ph: Math.random() * 6.283 };
  };
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth; h = window.innerHeight;
    cast.classList.toggle("compact", w <= 760 || (w <= 1280 && h > w));
    cv.width = w * dpr; cv.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const count = Math.min(220, Math.round(w * h / 9000));
    while (flakes.length < count) flakes.push(flake(true));
    flakes.length = count;
    if (reduce.matches) draw();
  }
  function draw() {
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.strokeStyle = "rgba(140, 165, 205, 0.55)";
    ctx.lineWidth = 0.8;
    for (const f of flakes) {
      ctx.globalAlpha = f.a;
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, 6.283);
      ctx.fill();
      ctx.stroke();
    }
  }
  function frame(ts) {
    fly(ts);
    const dt = last ? Math.min((ts - last) / 16.7, 3) : 1;
    last = ts; t += dt;
    for (const f of flakes) {
      f.y += f.vy * dt;
      f.x += (Math.sin(t * 0.012 + f.ph) * f.sway * 0.4 + 0.15) * dt;
      if (f.y > h + 8) Object.assign(f, flake(false));
      if (f.x > w + 8) f.x = -8; else if (f.x < -8) f.x = w + 8;
    }
    draw();
    frameId = requestAnimationFrame(frame);
  }
  let frameId;
  function syncMotion() {
    cancelAnimationFrame(frameId);
    document.body.classList.toggle("market-motion", !reduce.matches);
    if (reduce.matches) {
      flight.hidden = true;
      draw();
    } else {
      last = 0;
      frameId = requestAnimationFrame(frame);
    }
  }
  window.addEventListener("resize", resize);
  reduce.addEventListener("change", syncMotion);
  resize();
  syncMotion();
}
