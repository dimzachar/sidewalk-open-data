// All sounds are made here with Web Audio, so there are no sound files.
const Sound = (() => {
  let ctx, out, musicOut, noiseBuf, muted = false, timer, step = 0, nextAt = 0, heat = 0, playing = false;
  function start() {
    if (ctx) { ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ctx = new AC();
    const squeeze = ctx.createDynamicsCompressor();
    out = ctx.createGain(); out.gain.value = muted ? 0 : .8;
    out.connect(squeeze); squeeze.connect(ctx.destination);
    musicOut = ctx.createGain(); musicOut.gain.value = .3; musicOut.connect(out);
    noiseBuf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    timer = setInterval(schedule, 60);
  }
  function tone(type, f0, f1, dur, vol, at = ctx.currentTime, to = out) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type; o.frequency.setValueAtTime(f0, at); o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), at + dur);
    g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(.001, at + dur);
    o.connect(g); g.connect(to); o.start(at); o.stop(at + dur + .02);
  }
  function noise(freq, q, dur, vol, type = 'bandpass', at = ctx.currentTime, to = out) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = noiseBuf; f.type = type; f.frequency.value = freq; f.Q.value = q;
    g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(.001, at + dur);
    s.connect(f); f.connect(g); g.connect(to); s.start(at, Math.random() * .5); s.stop(at + dur + .02);
  }
  // Yiayia's voice: a buzz through two moving vowel filters. No words, all attitude.
  function babble(n, anger = 0) {
    const vowels = [[700, 1200], [450, 1900], [320, 2300], [480, 900], [350, 750]];
    let at = ctx.currentTime + .02;
    for (let i = 0; i < n; i++) {
      const len = .08 + Math.random() * .08, v = vowels[Math.random() * 5 | 0], pitch = (210 + anger * 110) * (1 + Math.random() * .35) * (i === n - 1 ? .8 : 1);
      const o = ctx.createOscillator(); o.type = 'sawtooth';
      o.frequency.setValueAtTime(pitch, at); o.frequency.linearRampToValueAtTime(pitch * (.8 + Math.random() * .4), at + len);
      for (const [k, hz] of v.entries()) {
        const f = ctx.createBiquadFilter(), g = ctx.createGain();
        f.type = 'bandpass'; f.frequency.value = hz; f.Q.value = 7;
        g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime((k ? .35 : .6) * (.7 + anger * .4), at + .015); g.gain.linearRampToValueAtTime(0, at + len);
        o.connect(f); f.connect(g); g.connect(out);
      }
      o.start(at); o.stop(at + len + .02); at += len + .015;
    }
  }
  const fx = {
    slap(v = 1) { noise(1500, .6, .16, 1.3 * v); noise(300, .7, .3, 1 * v, 'lowpass'); tone('sine', 170, 38, .35, 1.1 * v); },
    thud(v = 1) { tone('sine', 85, 30, .3, .55 * v); noise(160, .7, .2, .3 * v, 'lowpass'); },
    whistle(dur) { tone('sine', 1500, 380, dur, .13); },
    throw() { noise(700, 1.2, .3, .5); },
    tub() { [660, 880, 1320].forEach((f, i) => tone('triangle', f, f, .16, .28, ctx.currentTime + i * .06)); },
    drop() { [500, 380].forEach((f, i) => tone('square', f, f * .8, .12, .1, ctx.currentTime + i * .1)); },
    home() { [523, 659, 784, 1047, 1319].forEach((f, i) => tone('triangle', f, f, .3, .3, ctx.currentTime + i * .09)); },
    lose() { [392, 370, 349, 262].forEach((f, i) => tone('sawtooth', f, f * .96, i === 3 ? .8 : .24, .16, ctx.currentTime + i * .26)); },
    dive() { noise(900, 1, .2, .3); tone('sine', 300, 620, .16, .15); },
    pop() { tone('sine', 220, 900, .1, .4); },
    near() { tone('triangle', 900, 1500, .12, .22); tone('triangle', 1200, 1900, .14, .2, ctx.currentTime + .09); },
    seen() { tone('square', 620, 930, .1, .1); tone('square', 930, 930, .16, .1, ctx.currentTime + .11); },
    splash() { noise(800, .5, .9, .9, 'lowpass'); noise(3200, .8, .5, .35); },
    crunch() { noise(2400, 1, .25, .5); tone('square', 480, 440, .1, .08, ctx.currentTime + .2); tone('square', 600, 560, .1, .08, ctx.currentTime + .32); },
    shout() { [0, 1, 2].forEach(i => tone('sawtooth', 380 + i * 60, 460 + i * 50, .09, .14, ctx.currentTime + i * .1)); },
    ding() { tone('triangle', 1760, 1760, .12, .12); },
  };
  // The tune: our own, in the scale of a rebetiko, and faster as the night gets worse.
  const S = [0, 1, 4, 5, 7, 8, 10, 12, 13, 16];
  const LEAD = [4, -1, 4, 3, 2, -1, 1, 2, 3, -1, 3, 2, 1, -1, 0, -1, 4, -1, 5, 6, 7, -1, 6, 5, 4, 5, 4, 3, 2, 1, 0, -1, 7, -1, 7, 8, 9, -1, 8, 7, 6, -1, 5, 4, 5, -1, 4, -1, 3, 4, 5, 4, 3, 2, 1, 2, 1, -1, 2, 1, 0, -1, 0, -1];
  const BASS = [0, 7, 0, 7, 1, 8, 0, 7, 0, 7, -2, 5, 1, 8, 0, 7];
  const hz = n => 146.83 * Math.pow(2, n / 12);
  function pluck(f, at, vol) {
    for (const cents of [0, 7]) { const g = f * (1 + cents / 1700); tone('sawtooth', g, g, .22, vol * .45, at, musicOut); tone('triangle', g * 2, g * 2, .12, vol * .4, at, musicOut); }
  }
  function schedule() {
    if (!playing || !ctx) return;
    if (nextAt < ctx.currentTime - .3) nextAt = ctx.currentTime + .05;
    while (nextAt < ctx.currentTime + .2) {
      const len = .165 - heat * .055, n = LEAD[step % 64];
      if (n >= 0) { pluck(hz(12 + S[n]), nextAt, .5); if (heat > .55) pluck(hz(12 + S[n]), nextAt + len / 2, .28); }
      if (step % 4 === 0) tone('triangle', hz(BASS[(step >> 2) % 16] - 12), hz(BASS[(step >> 2) % 16] - 12), .3, .9, nextAt, musicOut);
      if (step % 4 === 2) pluck(hz(BASS[(step >> 2) % 16]), nextAt, .2);
      noise(step % 4 === 2 ? 5200 : 8000, 1, .04, step % 2 ? .1 : .22, 'highpass', nextAt, musicOut);
      nextAt += len; step++;
    }
  }
  const api = { start, music(on) { playing = on; step = 0; }, heat(h) { heat = Math.max(0, Math.min(1, h)); },
    babble(n, a) { if (ctx) babble(n, a); },
    toggle() { muted = !muted; if (out) out.gain.value = muted ? 0 : .8; return muted; }, get muted() { return muted; } };
  for (const k in fx) api[k] = (...a) => { if (ctx) fx[k](...a); };
  return api;
})();
