// The loading screen: the line drawing of the opening view (shell/intro.mp4) draws itself as the game loads, and the
// finished drawing gives way, piece by piece, to the same view in the game behind it.
// Registered with the page's intro-shell slot (ue.shell). The drawing follows the page's own progress bar; the bar and
// its line of text are the page's, restyled to the drawing.
//   - while the game loads: the bar and the page's status line;
//   - loaded, drawing not finished: the page's "Ready: click to play" (a click skips the rest of the drawing);
//   - drawing finished: the bar and the line go, and the game starts by itself.
// Safari and every iOS browser (all WebKit) are turned away first, where this page lives under the WebGL site
// (khizerkhalid.com/unreal/): WebKit's WebGPU hangs in the graphics driver on this scene and freezes the whole Mac
// (WindowServer watchdog reports, 2 Dec 2026). They get the classic site instead. Build/Deploy/ionos.htaccess does the
// same on the server, before anything is sent.
if (/^\/unreal(\/|$)/.test(location.pathname) && /^Apple/.test(navigator.vendor || '')) {
  location.replace('/?classic');
  throw new Error('Safari is sent to the classic site');
}
(() => {
  if (!window.ue || !ue.shell) return;
  const TAIL = 2.0;        // seconds of the film kept for after the game is ready
  const SPEED = 2;         // the film plays this many times faster than it used to, in catching up and in the tail
  const REVEAL = 2600;     // ms the drawing takes to give way to the game (the page waits at most 3 s)
  const PAPER = '#f4f2ec', INK = '#3b3d42';
  const el = (id) => document.getElementById(id);
  const reduced = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  let video = null, box = null, done = false, started = false;

  const css = document.createElement('style');
  css.textContent = `
    #cover{background:${PAPER}}
    #shell{background:${PAPER}}
    #shell video,#shell canvas{position:absolute;inset:0;width:100%;height:100%}
    #shell video{object-fit:cover}
    #art.shell{transition:opacity .5s ease-in-out}
    #art.shell.gone{opacity:0}
    #art.shell .title{top:max(5cqh,22px);bottom:auto}
    #art.shell #loader{width:min(46cqw,520px)}
    #art.shell .bar{height:2px;background:#3b3d4226;border:0;border-radius:0}
    #art.shell .bar>div{background:${INK};transition:width .5s linear}
    #art.shell #progress-text{margin-top:12px;color:${INK};font:500 12px/1.4 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase}
    #cover.handoff,#cover.handoff #shell{background:transparent}`;

  // The film's position follows the bar: it plays faster or slower, or waits, so the drawing is as far along as the load.
  function follow() {
    if (done || !video) return;
    requestAnimationFrame(follow);
    const length = video.duration;
    if (!(length > 0)) return;
    const state = document.body.dataset.cover;
    const ready = state === 'ready' || state === 'click' || state === 'lifted';
    if (ready && (video.ended || length - video.currentTime < 0.05)) {
      // The drawing is finished and the game is waiting behind it: no prompt, the game starts by itself.
      el('art').classList.add('gone');
      if (state === 'click' && !started) { started = true; el('cover').click(); }
      return;
    }
    const shown = Math.max(0, Math.min(1, (+el('progressbar').getAttribute('aria-valuenow') || 0) / 100));
    const target = ready ? length : shown * (length - TAIL);
    const ahead = target - video.currentTime;
    if (ahead <= 0.05) { if (!video.paused) video.pause(); return; }
    video.playbackRate = Math.max(0.1, Math.min(8 * SPEED, SPEED * (ready ? Math.max(1, ahead / 1.5) : ahead / 1.5)));
    if (video.paused) video.play().catch(() => {});
  }

  // The drawing as it stands goes onto a canvas, and holes open in it: first over the gate, then outward, each growing
  // with a soft edge until they meet, so the game shows through in pieces.
  function reveal(resolve) {
    const w = box.clientWidth, h = box.clientHeight;
    const scale = Math.min(2, window.devicePixelRatio || 1);
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(w * scale));
    canvas.height = Math.max(1, Math.round(h * scale));
    const g = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    // the film's frame, placed as object-fit: cover places it
    const vw = video.videoWidth || 16, vh = video.videoHeight || 9;
    const k = Math.max(W / vw, H / vh);
    const dw = vw * k, dh = vh * k, dx = (W - dw) / 2, dy = (H - dh) / 2;
    const frame = document.createElement('canvas');
    frame.width = W; frame.height = H;
    const fg = frame.getContext('2d');
    fg.fillStyle = PAPER; fg.fillRect(0, 0, W, H);
    try { fg.drawImage(video, dx, dy, dw, dh); } catch (e) { /* no frame decoded: plain paper dissolves */ }
    g.drawImage(frame, 0, 0);
    box.appendChild(canvas);
    video.style.visibility = 'hidden';
    el('cover').classList.add('handoff');

    // Seeds on a jittered grid; a seed opens later the farther it is from the gate (the middle, a little above centre).
    const cols = 9, rows = Math.max(4, Math.round(cols * H / W)), seeds = [];
    const cx = W * 0.5, cy = H * 0.46, far = Math.hypot(Math.max(cx, W - cx), Math.max(cy, H - cy));
    let n = 7;
    const rnd = () => { n = (n * 16807) % 2147483647; return n / 2147483647; };
    const cell = Math.max(W / cols, H / rows);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const x = (i + 0.2 + 0.6 * rnd()) * W / cols, y = (j + 0.2 + 0.6 * rnd()) * H / rows;
      seeds.push({ x, y, at: 0.62 * Math.hypot(x - cx, y - cy) / far + 0.1 * rnd(), r: cell * (1.15 + 0.5 * rnd()) });
    }
    const span = 0.28;     // the share of the reveal one hole takes to open
    const t0 = performance.now();
    function step(now) {
      const t = Math.min(1, (now - t0) / REVEAL);
      g.globalCompositeOperation = 'source-over';
      g.clearRect(0, 0, W, H);
      g.drawImage(frame, 0, 0);
      g.globalCompositeOperation = 'destination-out';
      for (const s of seeds) {
        const u = (t - s.at) / span;
        if (u <= 0) continue;
        const e = u >= 1 ? 1 : u * u * (3 - 2 * u);
        const r = s.r * (0.25 + 0.75 * e);
        const hole = g.createRadialGradient(s.x, s.y, 0, s.x, s.y, r);
        hole.addColorStop(0, 'rgba(0,0,0,' + e + ')');
        hole.addColorStop(0.55, 'rgba(0,0,0,' + e * 0.9 + ')');
        hole.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = hole;
        g.fillRect(s.x - r, s.y - r, 2 * r, 2 * r);
      }
      if (t < 1) { requestAnimationFrame(step); return; }
      g.clearRect(0, 0, W, H);
      resolve();
    }
    requestAnimationFrame(step);
  }

  ue.shell.register({
    show(container) {
      box = container;
      document.head.appendChild(css);
      el('steps').hidden = true;
      video = document.createElement('video');
      video.muted = true; video.playsInline = true; video.preload = 'auto';
      video.setAttribute('muted', ''); video.setAttribute('playsinline', ''); video.setAttribute('aria-hidden', 'true');
      video.src = 'shell/intro.mp4';
      container.appendChild(video);
      requestAnimationFrame(follow);
    },
    // The game starts (by itself at the end of the drawing, or on a click before that): the drawing as it stands gives way.
    handoff() {
      return new Promise((resolve) => {
        if (done) { resolve(); return; }
        done = true;
        el('art').classList.add('gone');
        if (video) video.pause();
        if (!video || !box || reduced) { el('cover').classList.add('handoff'); if (video) video.style.visibility = 'hidden'; resolve(); return; }
        reveal(resolve);
      });
    },
  });
})();

// Videos and music for the journey. The game says what it wants with DOM events (AJourneyPawn::PageEvent):
//   journey-video  detail = address of a video: a YouTube or Vimeo page, or a video file. Played over the view.
//   journey-music  detail = '1' or '0': shell/music.mp3, looped.
(() => {
  let audio = null, sheet = null;
  // Dressed as the game's overlay is: the accent runs from pink to orange, corners are square, labels are condensed capitals.
  const SUNSET = 'linear-gradient(90deg,#ff2e88,#ff9a3d)';
  const TYPE = "font:700 14px/1 'Roboto Condensed','Arial Narrow',system-ui,sans-serif;font-stretch:condensed;letter-spacing:.1em;text-transform:uppercase;";
  const close = () => { if (sheet) { sheet.remove(); sheet = null; } };
  const embed = (url) => {
    let m = url.match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{6,})/);
    if (m) return 'https://www.youtube-nocookie.com/embed/' + m[1] + '?autoplay=1&rel=0';
    m = url.match(/vimeo\.com\/(?:video\/)?(\d+)/);
    if (m) return 'https://player.vimeo.com/video/' + m[1] + '?autoplay=1';
    return null;
  };
  addEventListener('journey-video', (e) => {
    const url = String(e.detail || '');
    if (!/^(https?:\/\/|shell\/|media\/)/i.test(url)) return;
    close();
    sheet = document.createElement('div');
    sheet.style.cssText = 'position:fixed;inset:0;z-index:2147483000;background:rgba(12,10,20,.9);display:flex;align-items:center;justify-content:center';
    const frame = document.createElement('div');
    frame.style.cssText = 'position:relative;width:min(86vw,152vh);aspect-ratio:16/9;background:#000;border-top:3px solid;border-image:' + SUNSET + ' 1;box-shadow:0 20px 80px rgba(0,0,0,.6)';
    const src = embed(url);
    let player;
    if (src) {
      player = document.createElement('iframe');
      // The page is cross-origin isolated (the game's threads need that), which keeps ordinary embeds out: the frame
      // is loaded without credentials, which is allowed. Browsers without that get the link under the frame.
      player.setAttribute('credentialless', ''); player.credentialless = true;
      player.allow = 'autoplay; fullscreen; picture-in-picture'; player.allowFullscreen = true;
      player.src = src;
    } else {
      player = document.createElement('video');
      player.src = url; player.controls = true; player.autoplay = true; player.playsInline = true;
    }
    player.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;border:0';
    const x = document.createElement('button');
    x.textContent = 'Close';
    x.style.cssText = 'position:absolute;top:18px;right:22px;' + TYPE + 'color:#0c0a14;background:' + SUNSET + ';border:0;border-radius:2px;padding:10px 16px;cursor:pointer';
    x.onclick = close;
    sheet.onclick = (ev) => { if (ev.target === sheet) close(); };
    frame.appendChild(player); sheet.appendChild(frame); sheet.appendChild(x);
    if (src) {
      const out = document.createElement('a');
      out.href = url; out.target = '_blank'; out.rel = 'noopener';
      out.textContent = 'Watch on ' + (/vimeo/i.test(url) ? 'Vimeo' : 'YouTube') + ' \u2197';
      out.style.cssText = 'position:absolute;bottom:22px;left:50%;transform:translateX(-50%);' + TYPE + 'color:#fff;text-decoration:none;background:rgba(255,255,255,.06);border:1.5px solid rgba(255,255,255,.85);border-radius:2px;padding:9px 15px';
      sheet.appendChild(out);
    }
    document.body.appendChild(sheet);
    if (audio) audio.pause();
  });
  addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  // journey-link  detail = an address to open: a web page, a mailto:, or a file beside the page. A new tab if the
  // browser allows it from here; otherwise a button the visitor clicks, which it always allows.
  let offer = null;
  addEventListener('journey-link', (e) => {
    const url = String(e.detail || '');
    if (!/^(https?:\/\/|mailto:|shell\/|media\/)/i.test(url)) return;
    if (/^mailto:/i.test(url)) { location.href = url; return; }
    let w = null;
    try { w = window.open(url, '_blank', 'noopener'); } catch (err) { w = null; }
    if (w) return;
    if (offer) offer.remove();
    offer = document.createElement('a');
    offer.href = url; offer.target = '_blank'; offer.rel = 'noopener';
    let name = url;
    try { name = new URL(url, location.href).hostname.replace(/^www\./, '') || url; } catch (err) {}
    if (/^(shell|media)\//i.test(url)) name = url.split('/').pop();
    offer.textContent = 'Open ' + name + ' \u2197';
    offer.style.cssText = 'position:fixed;left:50%;top:22px;transform:translateX(-50%);z-index:2147483000;' + TYPE + 'color:#0c0a14;background:' + SUNSET + ';border-radius:2px;padding:12px 18px;text-decoration:none;box-shadow:0 8px 30px rgba(0,0,0,.45)';
    const mine = offer;
    offer.onclick = () => setTimeout(() => mine.remove(), 50);
    document.body.appendChild(offer);
    setTimeout(() => mine.remove(), 9000);
  });
  addEventListener('journey-music', (e) => {
    if (!audio) { audio = new Audio('shell/music.mp3'); audio.loop = true; audio.volume = 0.45; }
    if (e.detail === '1') audio.play().catch(() => {}); else audio.pause();
  });
  // The way back to the lighter WebGL site at the domain's root, when this page lives in a folder under it
  // (khizerkhalid.com/unreal/): a small link while the game loads, and again if the game cannot start or stops.
  // The root page sends desktop browsers with WebGPU here; "?classic" tells it not to for the rest of the visit.
  if (/^\/unreal(\/|$)/.test(location.pathname) && !/[?&](clean|record)(=|&|$)/.test(location.search)) {
    const back = document.createElement('a');
    back.id = 'classic-link';
    back.href = '/?classic';
    back.textContent = 'Slow to load? Open the classic version ↗';
    back.style.cssText = 'position:fixed;right:18px;bottom:16px;z-index:2147483000;font:500 12px/1.4 system-ui,sans-serif;letter-spacing:.08em;' +
      'color:#3b3d42;background:rgba(244,242,236,.86);border:1px solid rgba(59,61,66,.35);border-radius:2px;padding:8px 12px;text-decoration:none';
    document.body.appendChild(back);
    // Shown and hidden by style rules, not a timer: the link goes when the drawing has lifted, and comes back with
    // the page's "can't start" or "stopped" card.
    const rule = document.createElement('style');
    rule.textContent = 'body[data-cover="lifted"] #classic-link{display:none}' +
      'body:has(#cover.unsupported) #classic-link,body:has(#error[style*="block"]) #classic-link{display:block}';
    document.head.appendChild(rule);
  }
  // Filming (?clean in the address): the game draws nothing over the view; the page hides its own corner notes too,
  // and keeps the game's word on how far along the camera is (0..1) in window.journeyAt.
  if (/[?&]clean(=|&|$)/.test(location.search)) {
    const quiet = document.createElement('style');
    quiet.textContent = '#corner, #toast, #hint { display: none !important; }';
    document.head.appendChild(quiet);
    addEventListener('journey-at', (e) => { window.journeyAt = parseFloat(e.detail); });
  }
  // Filming it too (?record): shell/record.js makes a recording of the page's own pictures and takes the camera along.
  if (/[?&]record(=|&|$)/.test(location.search)) {
    const film = document.createElement('script');
    film.src = 'shell/record.js';
    document.head.appendChild(film);
  }
  // journey-fps  detail = the game's own frame rate, once a second while it is being measured (key P); '' ends it.
  let meter = null;
  addEventListener('journey-fps', (e) => {
    const text = String(e.detail || '');
    window.journeyFps = text;
    if (!text) { if (meter) { meter.remove(); meter = null; } return; }
    if (!meter) {
      meter = document.createElement('div');
      meter.style.cssText = 'position:fixed;right:14px;top:14px;z-index:2147483000;font:600 13px/1.2 ui-monospace,Menlo,monospace;color:#fff;background:rgba(12,10,20,.82);padding:7px 10px;border-radius:2px;pointer-events:none';
      document.body.appendChild(meter);
    }
    meter.textContent = text;
  });
})();
