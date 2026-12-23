// Pill Flight: a small game drawn on a <canvas>, with no libraries.
// Everything has a place in a 3D street (x: left/right, y: height, z: distance).
// project() turns that place into a point on the screen.
(function () {
  const game = document.getElementById('game');
  const canvas = document.getElementById('game-canvas');
  const panel = document.getElementById('game-panel');
  const message = document.getElementById('game-message');
  const startButton = document.getElementById('game-start');
  const stopButton = document.getElementById('game-stop');
  const pauseButton = document.getElementById('game-pause');
  const show = {
    time: document.getElementById('game-time'),
    score: document.getElementById('game-score'),
    lives: document.getElementById('game-lives'),
    best: document.getElementById('game-best'),
  };
  const ctx = canvas.getContext('2d');

  const ROUND_SECONDS = 60;
  const FAR = 170;       // how far we can see
  const PILL_Z = 10;     // the pill stays at this distance
  const CAMERA_Y = 5;
  const CATCH_SIZE = 2.4;   // good things are easy to catch
  const HIT_SIZE = 1.1;     // bad things must really touch the pill
  const MOVES = {           // event.code works with an Arabic keyboard too
    ArrowLeft: [-1, 0], KeyA: [-1, 0], ArrowRight: [1, 0], KeyD: [1, 0],
    ArrowUp: [0, 1], KeyW: [0, 1], ArrowDown: [0, -1], KeyS: [0, -1],
  };
  const KINDS = {
    water: { icon: '💧', points: 10 },
    heart: { icon: '❤️', points: 5, lives: 1 },
    germ: { icon: '🦠', lives: -1 },
    doom: { icon: '🦹', lives: -1, chases: true },
  };

  let width, height, zoom, horizon;
  let pill, items, buildings, keys, state, playing = false, paused = false, lastFrame = 0;

  // ---------- the 3D street ----------
  function resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    zoom = Math.min(width * 0.8, height * 1.1);
    horizon = height * 0.45;
  }

  function project(x, y, z) {
    const scale = zoom / z;
    return { x: width / 2 + x * scale, y: horizon + (CAMERA_Y - y) * scale, scale: scale };
  }

  function random(min, max) { return min + Math.random() * (max - min); }

  function newBuilding(side, z) {
    return { side: side, z: z, height: random(9, 26), hue: random(200, 235) };
  }

  function shape(points, color) {
    ctx.fillStyle = color;
    ctx.beginPath();
    points.forEach((p) => ctx.lineTo(p.x, p.y));
    ctx.fill();
  }

  function drawBuilding(b) {
    const near = Math.max(b.z, 2), far = b.z + 13;
    if (far <= near) return;
    const inner = b.side * 9, outer = b.side * 20;
    const light = 20 + 32 * Math.min(b.z / FAR, 1);   // far buildings fade into the sky
    // the wall that faces us, then the wall along the street
    shape([project(inner, 0, near), project(inner, b.height, near), project(outer, b.height, near), project(outer, 0, near)],
      `hsl(${b.hue} 35% ${light + 5}%)`);
    shape([project(inner, 0, near), project(inner, b.height, near), project(inner, b.height, far), project(inner, 0, far)],
      `hsl(${b.hue} 38% ${light}%)`);
    if (b.z > 110) return;
    for (let floor = 2; floor < b.height - 1; floor += 3) {
      for (let door = 1.5; door < 12; door += 4) {
        const z1 = b.z + door, z2 = z1 + 2;
        if (z1 < 2) continue;
        const lit = (floor * 7 + Math.round(door) * 3 + Math.round(b.hue)) % 4 !== 0;
        shape([project(inner, floor, z1), project(inner, floor + 1.5, z1), project(inner, floor + 1.5, z2), project(inner, floor, z2)],
          lit ? 'rgba(255, 214, 130, .75)' : 'rgba(10, 25, 45, .5)');
      }
    }
  }

  function drawStreet() {
    const sky = ctx.createLinearGradient(0, 0, 0, horizon);
    sky.addColorStop(0, '#1b3a66');
    sky.addColorStop(1, '#f3a96b');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, width, horizon + 1);
    ctx.fillStyle = '#3a4656';
    ctx.fillRect(0, horizon, width, height - horizon);
    shape([project(-7, 0, 2), project(-7, 0, FAR), project(7, 0, FAR), project(7, 0, 2)], '#27313e');
    for (let z = 12 - (state.distance % 12); z < FAR; z += 12) {
      const near = Math.max(z, 2);
      shape([project(-0.2, 0, near), project(-0.2, 0, near + 5), project(0.2, 0, near + 5), project(0.2, 0, near)], '#e8edf2');
    }
  }

  function drawItem(item) {
    const p = project(item.x, item.y, item.z);
    ctx.font = `${Math.max(p.scale * 1.7, 4)}px "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#fff';
    ctx.fillText(KINDS[item.kind].icon, p.x, p.y);
  }

  function drawPill() {
    const p = project(pill.x, pill.y, PILL_Z), size = p.scale;
    const shadow = project(pill.x, 0, PILL_Z);
    ctx.fillStyle = 'rgba(0, 0, 0, .3)';
    ctx.beginPath();
    ctx.ellipse(shadow.x, shadow.y, size * 0.9, size * 0.2, 0, 0, Math.PI * 2);
    ctx.fill();
    if (state.safe > 0 && Math.floor(state.safe * 10) % 2) return;   // blink after a hit

    ctx.save();
    ctx.translate(p.x, p.y);
    ctx.rotate(-0.5 + (pill.toX - pill.x) * 0.12);
    ctx.fillStyle = '#ffb347';   // the flame
    ctx.beginPath();
    ctx.moveTo(-size, -size * 0.3);
    ctx.lineTo(-size * random(1.6, 2.3), 0);
    ctx.lineTo(-size, size * 0.3);
    ctx.fill();
    ctx.beginPath();
    ctx.roundRect(-size * 1.1, -size * 0.5, size * 2.2, size, size * 0.5);
    ctx.clip();
    ctx.fillStyle = '#fdfefe';
    ctx.fillRect(-size * 1.1, -size * 0.5, size * 1.1, size);
    ctx.fillStyle = '#f39a1e';
    ctx.fillRect(0, -size * 0.5, size * 1.1, size);
    ctx.fillStyle = 'rgba(255, 255, 255, .45)';
    ctx.fillRect(-size * 0.9, -size * 0.32, size * 1.8, size * 0.16);
    ctx.restore();
  }

  function draw() {
    drawStreet();
    buildings.sort((a, b) => b.z - a.z).forEach(drawBuilding);
    items.sort((a, b) => b.z - a.z);
    items.filter((i) => i.z >= PILL_Z).forEach(drawItem);
    drawPill();
    items.filter((i) => i.z < PILL_Z).forEach(drawItem);
  }

  // ---------- the rules ----------
  function reset() {
    pill = { x: 0, y: 4, toX: 0, toY: 4 };
    items = [];
    keys = {};
    state = { time: ROUND_SECONDS, score: 0, lives: 3, distance: 0, nextItem: 0.5, nextDoom: 10, safe: 0 };
    buildings = [];
    for (let z = 0; z < FAR; z += 15) buildings.push(newBuilding(-1, z), newBuilding(1, z));
  }

  function addItem(kind) {
    items.push({ kind: kind, x: random(-5.5, 5.5), y: random(2.5, 6.5), z: FAR * 0.8 });
  }

  function update(seconds) {
    const speed = 30 + (ROUND_SECONDS - state.time) * 0.45;   // faster and faster
    state.time -= seconds;
    state.distance += speed * seconds;
    state.safe -= seconds;

    for (const code in keys) {
      pill.toX += MOVES[code][0] * 15 * seconds;
      pill.toY += MOVES[code][1] * 12 * seconds;
    }
    pill.toX = Math.max(-5.5, Math.min(5.5, pill.toX));
    pill.toY = Math.max(1, Math.min(8.5, pill.toY));
    const follow = Math.min(seconds * 16, 1);
    pill.x += (pill.toX - pill.x) * follow;
    pill.y += (pill.toY - pill.y) * follow;

    buildings.forEach((b) => {
      b.z -= speed * seconds;
      if (b.z < -13) Object.assign(b, newBuilding(b.side, b.z + 180));
    });

    state.nextItem -= seconds;
    if (state.nextItem <= 0) {
      const luck = Math.random();
      addItem(luck < 0.55 ? 'water' : luck < 0.62 ? 'heart' : 'germ');
      state.nextItem = random(0.25, 0.55);
    }
    state.nextDoom -= seconds;
    if (state.nextDoom <= 0) {
      addItem('doom');
      state.nextDoom = 9;
    }

    items = items.filter((item) => {
      const before = item.z;
      item.z -= speed * seconds;
      if (KINDS[item.kind].chases && item.z > PILL_Z + 12) {
        item.x += (pill.x - item.x) * seconds * 1.2;
        item.y += (pill.y - item.y) * seconds * 1.2;
      }
      const passing = before >= PILL_Z && item.z < PILL_Z;
      const size = KINDS[item.kind].points ? CATCH_SIZE : HIT_SIZE;
      if (passing && Math.hypot(item.x - pill.x, item.y - pill.y) < size) return !touch(KINDS[item.kind]);
      return item.z > 2;
    });

    if (state.time <= 0 || state.lives <= 0) finish();
  }

  // Returns true when the item is used up.
  function touch(kind) {
    if (kind.lives < 0) {
      if (state.safe > 0) return false;
      state.safe = 1.5;
    }
    state.score += kind.points || 0;
    state.lives = Math.min(state.lives + (kind.lives || 0), 3);
    return true;
  }

  function showNumbers() {
    show.time.textContent = Math.max(Math.ceil(state.time), 0);
    show.score.textContent = state.score;
    show.lives.textContent = '❤️'.repeat(Math.max(state.lives, 0));
  }

  // The best score stays on this device only.
  function readBest() {
    try { return Number(localStorage.getItem('pill-best')) || 0; } catch (e) { return 0; }
  }
  function saveBest(score) {
    try { localStorage.setItem('pill-best', score); } catch (e) {}
  }

  function start() {
    reset();
    paused = false;
    stopButton.hidden = true;
    panel.hidden = true;
    playing = true;
    document.body.classList.add('playing');   // hides the round buttons
    game.scrollIntoView({ block: 'center' });
    lastFrame = performance.now();
    canvas.focus({ preventScroll: true });
    requestAnimationFrame(frame);
  }

  function pause() {
    if (!playing) return;
    playing = false;
    paused = true;
    keys = {};
    message.textContent = game.dataset.paused;
    startButton.textContent = game.dataset.resume;
    stopButton.hidden = false;
    panel.hidden = false;
    startButton.focus({ preventScroll: true });
  }

  function resume() {
    paused = false;
    stopButton.hidden = true;
    panel.hidden = true;
    playing = true;
    lastFrame = performance.now();   // the time spent paused does not count
    canvas.focus({ preventScroll: true });
    requestAnimationFrame(frame);
  }

  function finish() {
    playing = false;
    paused = false;
    stopButton.hidden = true;
    document.body.classList.remove('playing');
    const isBest = state.score > readBest();
    if (isBest) saveBest(state.score);
    show.best.textContent = readBest();
    message.textContent = `${isBest ? game.dataset.best : game.dataset.over} ${state.score}`;
    startButton.textContent = game.dataset.again;
    panel.hidden = false;
    startButton.focus({ preventScroll: true });
  }

  function frame(now) {
    if (!playing) return;
    const seconds = Math.min((now - lastFrame) / 1000, 0.05);   // also pauses when the page is hidden
    lastFrame = now;
    update(seconds);
    draw();
    showNumbers();
    if (playing) requestAnimationFrame(frame);
  }

  // ---------- controls: arrows, mouse or finger ----------
  let finger = null;   // where the finger was a moment ago
  canvas.addEventListener('pointerdown', (event) => { finger = event; });
  canvas.addEventListener('pointermove', (event) => {
    if (!playing) return;
    const scale = zoom / PILL_Z;
    if (event.pointerType === 'touch') {   // swipe anywhere: the pill moves the same way, a little faster
      if (finger) {
        pill.toX += (event.clientX - finger.clientX) / scale * 1.5;
        pill.toY -= (event.clientY - finger.clientY) / scale * 1.5;
      }
      finger = event;
    } else {                               // the pill goes where the mouse is
      const box = canvas.getBoundingClientRect();
      pill.toX = (event.clientX - box.left - width / 2) / scale;
      pill.toY = CAMERA_Y - (event.clientY - box.top - horizon) / scale;
    }
  });
  window.addEventListener('keydown', (event) => {
    if (!playing || !MOVES[event.code]) return;
    event.preventDefault();
    keys[event.code] = true;
  });
  window.addEventListener('keyup', (event) => { delete keys[event.code]; });
  window.addEventListener('blur', () => { keys = {}; });
  window.addEventListener('resize', () => { resize(); draw(); });
  startButton.addEventListener('click', () => (paused ? resume() : start()));
  stopButton.addEventListener('click', finish);
  pauseButton.addEventListener('click', pause);
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });   // switching tabs or apps pauses
  window.addEventListener('keydown', (event) => {
    if (event.code === 'Escape' || event.code === 'KeyP') {
      if (playing) pause();
      else if (paused) resume();
    }
  });

  reset();
  resize();
  draw();
  showNumbers();
  show.best.textContent = readBest();
})();
