// Filming the journey from inside the page (loaded by intro.js when the address has ?record): a 1920x1080 recording of
// the loading film, its giving way to the game, and the game's own picture, with nothing of the page's text in it, and
// the camera taken along the whole route at an even pace. Nothing of the screen is captured, only this page's pictures.
//
//   ?clean&record            record, and scroll by itself from the bench to the end of the route
//   &rate=14                 wheel units a second while scrolling (the pace)
//   &hold=6                  seconds held on the opening view and on the last view
//   &to=http://localhost:8912  where the recording is sent, piece by piece (Tools/record_receiver.py writes the file)
//
// window.journeyRecord tells how it stands: { state, at, sent, seconds }.
(() => {
  const q = new URLSearchParams(location.search);
  const RATE = parseFloat(q.get('rate') || '14');
  const HOLD = parseFloat(q.get('hold') || '6');
  const TO = q.get('to') || 'http://localhost:8912';
  const W = 1920, H = 1080, PAPER = '#f4f2ec';
  const status = window.journeyRecord = { state: 'loading', at: 0, sent: 0, seconds: 0, error: '' };

  const out = document.createElement('canvas');
  out.width = W; out.height = H;
  const g = out.getContext('2d', { alpha: false });
  g.imageSmoothingQuality = 'high';

  // A picture placed as object-fit: cover places it.
  function cover(src, sw, sh) {
    if (!(sw > 0 && sh > 0)) return;
    const k = Math.max(W / sw, H / sh);
    const dw = sw * k, dh = sh * k;
    try { g.drawImage(src, (W - dw) / 2, (H - dh) / 2, dw, dh); } catch (e) { /* not ready */ }
  }

  let gameShown = false;
  function paint() {
    requestAnimationFrame(paint);
    const game = document.getElementById('canvas');
    const shell = document.getElementById('shell');
    const film = shell && shell.querySelector('video');
    const sheet = shell && shell.querySelector('canvas');
    const state = document.body.dataset.cover;
    g.globalAlpha = 1;
    g.fillStyle = PAPER;
    g.fillRect(0, 0, W, H);
    // The game's picture, once the game is running behind the drawing.
    if (game && (gameShown || sheet || state === 'lifted')) {
      gameShown = true;
      cover(game, game.width, game.height);
    }
    // Over it: the drawing as it gives way (the sheet with holes opening in it), or before that the film itself.
    const coverEl = document.getElementById('cover');
    const up = coverEl && getComputedStyle(coverEl).display !== 'none' && !coverEl.hidden;
    if (up && sheet && sheet.width > 1) {
      cover(sheet, sheet.width, sheet.height);
    } else if (up && film && film.style.visibility !== 'hidden' && film.readyState >= 2) {
      cover(film, film.videoWidth, film.videoHeight);
    }
  }
  requestAnimationFrame(paint);

  // The recording, sent away in pieces as it is made, in order.
  const kinds = ['video/mp4;codecs=avc1.640033', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm'];
  const kind = kinds.find((k) => window.MediaRecorder && MediaRecorder.isTypeSupported(k)) || '';
  status.kind = kind;
  let recorder = null, queue = Promise.resolve(), started = 0;
  function send(path, body) {
    queue = queue.then(() => fetch(TO + path, { method: 'POST', body }).then(() => { status.sent++; })
      .catch((e) => { status.error = String(e); }));
    return queue;
  }
  function begin() {
    const stream = out.captureStream(60);
    recorder = new MediaRecorder(stream, { mimeType: kind, videoBitsPerSecond: 45e6 });
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) send('/piece', e.data); };
    recorder.onstop = () => { send('/done', kind).then(() => { status.state = 'saved'; }); };
    send('/start', kind);
    recorder.start(1000);
    started = performance.now();
  }
  try { begin(); } catch (e) { status.error = String(e); status.state = 'failed'; }

  // The game's word on how far along the camera is.
  addEventListener('journey-at', (e) => { status.at = parseFloat(e.detail) || 0; });

  // The ride: held on the opening view, then the wheel turned evenly until the route is done, then held again.
  let phase = 'wait', mark = 0, last = 0, carry = 0, stuckAt = -1, stuckSince = 0;
  function drive(now) {
    requestAnimationFrame(drive);
    status.seconds = (now - started) / 1000;
    const dt = Math.min(0.1, (now - (last || now)) / 1000);
    last = now;
    const lifted = document.body.dataset.cover === 'lifted' || !document.getElementById('cover') ||
      getComputedStyle(document.getElementById('cover')).display === 'none';
    if (phase === 'wait') {
      if (lifted) { phase = 'open'; mark = now; status.state = 'opening'; }
    } else if (phase === 'open') {
      if (now - mark > HOLD * 1000) { phase = 'ride'; status.state = 'riding'; stuckSince = now; }
    } else if (phase === 'ride') {
      carry += RATE * dt;
      const game = document.getElementById('canvas');
      if (carry >= 0.02 && game) {
        // one small turn of the wheel: deltaY in pixels, 100 to the notch
        game.dispatchEvent(new WheelEvent('wheel', { deltaY: carry * 100, deltaMode: 0, bubbles: true, cancelable: true,
          clientX: innerWidth / 2, clientY: innerHeight / 2, view: window }));
        carry = 0;
      }
      if (Math.abs(status.at - stuckAt) > 0.0005) { stuckAt = status.at; stuckSince = now; }
      if (status.at > 0.9985 || now - stuckSince > 12000) { phase = 'end'; mark = now; status.state = 'ending'; }
    } else if (phase === 'end') {
      if (now - mark > HOLD * 1000) {
        phase = 'over';
        status.state = 'saving';
        try { recorder.stop(); } catch (e) { status.error = String(e); }
      }
    }
  }
  requestAnimationFrame(drive);
})();
