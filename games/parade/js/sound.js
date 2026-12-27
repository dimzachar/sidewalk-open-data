// The band, made in code. It starts as one drum, and an instrument joins as the line grows.
let ctx, out, next = 0, step = 0, size = 0, on = true, playing = false;
const hz = (n) => 440 * 2 ** ((n - 69) / 12);
// a march of our own: eight bars of eighths, 0 is silence
const TUNE = [67, 0, 72, 72, 76, 0, 72, 0, 74, 74, 71, 0, 67, 0, 0, 0, 67, 0, 74, 74, 77, 0, 74, 0, 76, 79, 76, 74, 72, 0, 0, 0,
  76, 0, 77, 76, 74, 0, 72, 0, 74, 0, 76, 74, 71, 0, 67, 0, 69, 71, 72, 74, 76, 74, 72, 69, 71, 67, 69, 71, 72, 0, 72, 0];
const BASS = [48, 43, 48, 43, 43, 50, 43, 47, 43, 50, 43, 50, 48, 43, 48, 48, 48, 43, 48, 48, 43, 50, 43, 43, 45, 52, 50, 43, 43, 43, 48, 48];
function tone(n, at, long, loud, type = 'square', slide = 0) {
  const o = ctx.createOscillator(), g = ctx.createGain(), f = ctx.createBiquadFilter();
  o.type = type; o.frequency.setValueAtTime(hz(n), at);
  if (slide) o.frequency.linearRampToValueAtTime(hz(n + slide), at + long);
  f.type = 'lowpass'; f.frequency.value = type === 'sawtooth' ? 1700 : 2400;
  g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + 0.015); g.gain.exponentialRampToValueAtTime(0.0008, at + long);
  o.connect(f).connect(g).connect(out); o.start(at); o.stop(at + long + 0.02);
}
let noise;
function hit(at, high, loud, long) {
  noise ??= (() => { const b = ctx.createBuffer(1, ctx.sampleRate / 2, ctx.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; return b; })();
  const s = ctx.createBufferSource(), g = ctx.createGain(), f = ctx.createBiquadFilter();
  s.buffer = noise; f.type = high ? 'highpass' : 'lowpass'; f.frequency.value = high || 160;
  g.gain.setValueAtTime(loud, at); g.gain.exponentialRampToValueAtTime(0.0008, at + long);
  s.connect(f).connect(g).connect(out); s.start(at); s.stop(at + long);
}
export const sound = {
  start() {
    try {
      if (!ctx) { ctx = new (window.AudioContext || window.webkitAudioContext)(); out = ctx.createGain(); out.gain.value = on ? 0.5 : 0; const c = ctx.createDynamicsCompressor(); out.connect(c).connect(ctx.destination); }
      ctx.resume?.(); next = ctx.currentTime + 0.05; step = 0; playing = true;
    } catch { ctx = null; }
  },
  stop() { playing = false; },
  size(n) { size = n; },
  mute(m) { on = !m; if (out) out.gain.value = on ? 0.5 : 0; },
  tick() {
    if (!ctx || !playing) return;
    const len = 60 / 122 / 2;
    if (next < ctx.currentTime - 0.3) next = ctx.currentTime + 0.02;
    while (next < ctx.currentTime + 0.15) {
      const i = step % 64, m = TUNE[i];
      if (i % 4 === 0) hit(next, 0, 0.9, 0.16);
      if (i % 4 === 2) hit(next, 1800, 0.22, 0.1);
      if (i % 2 === 0 && size >= 5) tone(BASS[i / 2], next, 0.26, 0.34, 'triangle');
      if (m && size >= 3) tone(m, next, 0.2, 0.09, 'square');
      if (m && size >= 14) tone(m + 12, next, 0.13, 0.05, 'triangle');
      if (m && size >= 22) tone(m - 12, next, 0.24, 0.1, 'sawtooth');
      if (m && size >= 34) { tone(m + 4 - ([1, 3, 6, 8, 10].includes((m + 4) % 12) ? 1 : 0), next, 0.2, 0.06, 'sawtooth'); hit(next, 6500, 0.08, 0.05); }
      next += len; step++;
    }
  },
  joined(n) { if (ctx) for (let i = 0; i < Math.min(3, n); i++) tone(79 + i * 4, ctx.currentTime + i * 0.05, 0.12, 0.16, 'triangle'); },
  stole() { if (ctx) [72, 76, 79, 84].forEach((n, i) => tone(n, ctx.currentTime + i * 0.06, 0.16, 0.16, 'square')); },
  // the sad trombone
  squeezed() { if (ctx) tone(55, ctx.currentTime, 0.42, 0.3, 'sawtooth', -7); },
  cut() { if (ctx) [60, 59, 58, 57].forEach((n, i) => tone(n - 5, ctx.currentTime + i * 0.13, i === 3 ? 0.5 : 0.14, 0.24, 'sawtooth', i === 3 ? -2 : 0)); },
  end() { if (ctx) [60, 64, 67, 72, 67, 72].forEach((n, i) => tone(n, ctx.currentTime + 0.1 + i * 0.13, i === 5 ? 0.8 : 0.16, 0.2, 'sawtooth')); },
};
