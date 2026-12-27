// All sound is made here, with no files. The tune is our own, in the Hijaz scale.
let ctx, out, music, noise, quiet = false, timer, beat = 0, due = 0, panic = 0;
const NOTE = { D: 62, e: 63, F: 66, G: 67, A: 69, b: 70, C: 72, d: 74, '-': 0 };
const TUNE = 'DeFGAGFe FGAbAGFG AbCdCbAG FGFeD-D- dCbACbAG bAGFAGFe FeDeFGAb AGFeD-D-'.replace(/ /g, '');
const CHORD = ['D', 'D', 'G', 'D', 'G', 'D', 'e', 'D'];

export function wake() {
  if (!ctx) {
    const A = window.AudioContext || window.webkitAudioContext;
    if (!A) return;
    ctx = new A();
    out = ctx.createGain(); out.gain.value = quiet ? 0 : 0.8;
    const squash = ctx.createDynamicsCompressor();
    out.connect(squash).connect(ctx.destination);
    music = ctx.createGain(); music.gain.value = 0.3; music.connect(out);
    noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const d = noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    due = ctx.currentTime + 0.1;
    timer = setInterval(play, 60);
  }
  ctx.resume?.().catch?.(() => {});
}
export function mute(on) { quiet = on; if (out) out.gain.value = on ? 0 : 0.8; }
export function hurry(v) { panic = v; }
export function rest(on) { if (music) music.gain.value = on ? 0.13 : 0.3; }

const hz = (n) => 440 * 2 ** ((n - 69) / 12);
function tone(type, from, to, len, vol, at = ctx.currentTime, into = out) {
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = type; o.frequency.setValueAtTime(from, at); o.frequency.exponentialRampToValueAtTime(Math.max(20, to), at + len);
  g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(0.001, at + len);
  o.connect(g).connect(into); o.start(at); o.stop(at + len + 0.02);
}
function hiss(freq, len, vol, kind = 'lowpass', at = ctx.currentTime, into = out) {
  const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
  s.buffer = noise; f.type = kind; f.frequency.value = freq;
  g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(0.001, at + len);
  s.connect(f).connect(g).connect(into); s.start(at, Math.random() * 0.5); s.stop(at + len);
}
function pluck(n, at, vol) { for (const [k, v] of [[1, 1], [1.004, 0.7], [2, 0.35]]) tone('sawtooth', hz(n) * k, hz(n) * k, 0.24, vol * v * 0.22, at, music); }
function play() {
  if (ctx.state !== 'running') return;
  if (due < ctx.currentTime - 0.3) due = ctx.currentTime;
  while (due < ctx.currentTime + 0.18) {
    const step = 60 / (118 + 74 * panic) / 2, n = NOTE[TUNE[beat % TUNE.length]], root = NOTE[CHORD[(beat >> 3) % 8]] - 24;
    if (n) { pluck(n, due, 1); if (beat % 8 > 5) pluck(n, due + step / 2, 0.6); }
    if (beat % 4 === 0) tone('triangle', hz(root), hz(root), 0.3, 0.7, due, music);
    if (beat % 2) for (const k of [12, 16, 19]) tone('triangle', hz(root + k), hz(root + k), 0.1, 0.2, due, music);
    hiss(7000, 0.03, beat % 2 ? 0.12 : 0.05, 'highpass', due, music);
    due += step; beat++;
  }
}

const SOUNDS = {
  thud: (p) => { tone('sine', 150, 45, 0.18, 0.5 * p); hiss(500, 0.12, 0.5 * p); },
  wood: (p) => { tone('square', 210, 120, 0.06, 0.12 * p); hiss(1400, 0.07, 0.4 * p); },
  metal: (p) => { for (const f of [523, 811, 1310]) tone('square', f, f * 0.98, 0.25, 0.05 * p); hiss(3000, 0.12, 0.3 * p, 'highpass'); },
  glass: () => { hiss(4500, 0.5, 0.6, 'highpass'); for (let i = 0; i < 9; i++) tone('sine', 2200 + Math.random() * 3500, 1800, 0.18, 0.09, ctx.currentTime + Math.random() * 0.45); },
  plate: () => { for (let i = 0; i < 4; i++) tone('sine', 1500 + Math.random() * 1400, 1200, 0.12, 0.09, ctx.currentTime + i * 0.05); },
  splat: () => { hiss(700, 0.2, 0.7); tone('sine', 300, 60, 0.15, 0.4); },
  meow: () => { const t = ctx.currentTime; tone('sawtooth', 520, 900, 0.16, 0.1, t); tone('sawtooth', 900, 420, 0.32, 0.1, t + 0.15); },
  horn: () => { const t = ctx.currentTime; for (const d of [0, 0.22]) { tone('square', 415, 415, 0.16, 0.12, t + d); tone('square', 523, 523, 0.16, 0.1, t + d); } },
  alarm: () => { const t = ctx.currentTime; for (let i = 0; i < 8; i++) tone('square', i % 2 ? 620 : 930, i % 2 ? 620 : 930, 0.17, 0.05, t + i * 0.18); },
  grunt: (p) => { const f = 110 + Math.random() * 60; tone('sawtooth', f * 1.4, f, 0.16, 0.13 * p); },
  yell: () => { const t = ctx.currentTime, f = 170 + Math.random() * 90; for (let i = 0; i < 4; i++) tone('sawtooth', f * (1 + Math.random() * 0.5), f, 0.1, 0.08, t + i * 0.11); },
  coin: () => { const t = ctx.currentTime; tone('square', 988, 988, 0.07, 0.07, t); tone('square', 1319, 1319, 0.25, 0.07, t + 0.07); },
  sip: () => { for (let i = 0; i < 5; i++) tone('sine', 300 + i * 90, 420 + i * 90, 0.06, 0.15, ctx.currentTime + i * 0.07); },
  flap: () => { for (let i = 0; i < 10; i++) hiss(1200, 0.05, 0.25, 'bandpass', ctx.currentTime + i * 0.055); },
  whoosh: () => { hiss(900, 0.35, 0.5, 'bandpass'); tone('sine', 520, 90, 0.7, 0.18); },
  tick: () => tone('square', 1200, 1200, 0.04, 0.05),
  bell: () => { for (const f of [784, 1175]) tone('triangle', f, f, 0.5, 0.2); },
  cheer: () => { const t = ctx.currentTime; [62, 66, 69, 74, 78].forEach((n, i) => tone('square', hz(n), hz(n), 0.3, 0.08, t + i * 0.09)); hiss(2500, 1.2, 0.2, 'bandpass'); },
};
const last = {};
export function sound(name, power = 1) {
  if (!ctx || ctx.state !== 'running' || quiet) return;
  if (ctx.currentTime - (last[name] ?? -1) < 0.06) return;
  last[name] = ctx.currentTime;
  SOUNDS[name](Math.min(1, power));
}
