/* Follows a visitor along a route or a round walk of the walking routes (route.js), which fetch this file when "Guide me" is pressed.
   - plan() turns the route into what a walker needs: its line in metres, its sections with the sidewalks on the left and the right of the walking direction, and the events:
     turns, and places where a sidewalk ends, gets narrower or wider, or is no longer known.
   - tracker() takes the positions of the phone and says where on the route they are, or that they are too vague, off the route, going back, or at the end.
   - start() is the screen: the map moves along, and the panel says in a few large words what comes next. Sound and vibration are off at first.
   What it must never say: which sidewalk somebody is on, because a phone is often wrong by more than the width of a street, and that a street or a crossing is safe.
   A sidewalk that no source describes is called unknown. Planned widths are not in the routes, so they never get here.
   The position is asked for only after the press, stays in this file, and is neither stored nor sent, nor put into the address or a message about a fault. All limits below are this map's own choices. */
const Follow = (() => {
  const VAGUE = 50; // a position that may be wrong by more metres than this gives no directions
  const AWAY = 30, AGAIN = 3; // off the route: further from it than this, and than the position may be wrong, so many times one after the other
  const ROUGH = 60; // with a phone that is very wrong, it takes no more than so many metres to be off the route
  const SILENT = 20; // seconds without a position after which the page says so
  const SOON = 60, HERE = 20; // metres before an event at which it is announced
  const END = 25; // the walk is over this close to its end
  const TURN = 35, ROUND = 150; // degrees
  const NEAR = 12; // junctions within so many metres are one place to turn
  const SHORT = 4, TWICE = 50; // two turns in one place are both said when so many metres lie between them, and each has so many degrees
  const LOOK = 15; // metres before and after a junction that give its direction
  const LEAST = 10; // a piece of the same street shorter than this gets no words of its own, unless it has steps

  // ---- the route
  /** What a width class means. 1.5 m is the line, as in round.js: a class with 1.5 m inside it is "between". */
  function level(c) {
    if (c == null || c === 'road') return null;
    if (c === 'none') return 0;
    const n = c.replace(/^[<>≤≥]=?/, '').split('-').map(Number), from = /^[<≤]/.test(c) ? 0 : n[0], to = /^[>≥]/.test(c) ? Infinity : n.at(-1);
    return from >= 1.5 ? 3 : to <= 1.5 ? 1 : 2;
  }

  /** route is what Walk.told() gives. sides(p) gives the classes of a stretch, left and right as it was drawn, and middle(p, side) whether that side is the middle of a divided road.
      crossings says whether crossings without ramps matter to the visitor. */
  function plan(route, scale, { sides, middle = () => false, crossings = false }) {
    const line = [], at = [], sections = [], bounds = [];
    let s = 0;
    for (const { xy } of route.legs) for (const [i, c] of xy.entries()) {
      const q = [c[0] * scale[0], c[1] * scale[1]], l = line.at(-1), m = l ? Math.hypot(q[0] - l[0], q[1] - l[1]) : 0;
      if (l && (m < 0.01 || !i)) continue; // legs meet in one point
      (s += m), line.push(q), at.push(s);
    }
    const whole = s, starts = [];
    s = 0;
    for (const l of route.legs) {
      const p = l.p, kind = { steps: 'steps', ped: 'ped', path: 'path', rebuilt: 'rebuilt' }[l.kind], gap = p.kind === 'gap'; // a gap leads from one street to the next
      let [left, right] = [null, null], pair = false;
      if (!kind && !p.link && !p.footpath && !p.rebuilt) { // the widths of a rebuilt street are from before the works
        [left, right] = sides(p).map((c, i) => c ?? (middle(p, i) ? 'road' : null));
        pair = p.survey_sidewalk_narrower_m != null; // the source does not say which sidewalk is on which side
        if (l.back && !pair) [left, right] = [right, left];
      }
      const o = { from: s, to: s + l.m, p, name: p.street_name || null, kind, left, right, pair }, last = sections.at(-1);
      const same = last && last.name === o.name && last.kind === o.kind;
      starts.push(s), (s += l.m);
      if (last && (gap || (same && ((last.left === left && last.right === right && last.pair === pair) || (l.m < LEAST && kind !== 'steps'))))) last.to = s;
      else sections.push(o);
      bounds.push(s);
    }
    bounds.pop();
    const way = { line, at, m: whole, sections };
    // junctions that lie close together are one place to turn
    const places = [];
    for (const b of bounds) places.at(-1) && b - places.at(-1).s < NEAR ? (places.at(-1).to = b) : places.push({ s: b, to: b });
    const events = [], course = (p, q) => { const [a, b] = [point(way, p), point(way, q)]; return [b[0] - a[0], b[1] - a[1]]; };
    const bend = (u, v) => (Math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]) * 180) / Math.PI, side = d => (d > 0 ? 'left' : 'right');
    for (const [i, o] of places.entries()) {
      // the direction before and after, without what belongs to the places next to it
      const from = Math.max(0, o.s - LOOK, Math.min(places[i - 1]?.to ?? 0, o.s - SHORT)), to = Math.min(whole, o.to + LOOK, Math.max(places[i + 1]?.s ?? whole, o.to + SHORT));
      const u = course(from, o.s), v = course(o.to, to), angle = bend(u, v), before = section(way, o.s - 0.5), after = section(way, o.to + 0.5);
      const e = { s: o.s, to: o.to, turn: Math.abs(angle) >= ROUND ? 'back' : Math.abs(angle) >= TURN ? side(angle) : null, section: after, street: before.name !== after.name, walk: before === after ? null : change(before, after) };
      if (o.to - o.s >= SHORT) {
        // two turns in one place, such as left and at once right where a street goes on a little further along
        const w = course(o.s, o.to), [one, two] = [bend(u, w), bend(w, v)];
        const [less, most] = [Math.abs(one), Math.abs(two)].sort((a, b) => a - b);
        if (most >= TWICE && less >= TURN) (e.turn = side(one)), (e.then = side(two));
        else if (most >= TWICE) e.turn ||= side(Math.abs(one) > Math.abs(two) ? one : two);
      } else if (!e.turn) {
        // a street that bends just before or after its corner hides the turn from the look above
        const [close, far] = [LOOK / 2, 2 * LOOK].map(m => bend(course(Math.max(0, o.s - m), o.s), course(o.to, Math.min(whole, o.to + m))));
        if (Math.abs(close) >= TWICE && Math.abs(far) >= TURN && close * far > 0) e.turn = side(close);
      }
      // steps between two junctions that are one place to turn: neither the street before nor the one after has them
      const on = before.kind === 'steps' && after.kind === 'steps'; // a short landing between two flights gets no word
      e.steps = !on && sections.some(x => x.kind === 'steps' && x.from > o.s - 0.01 && x.from < o.to + 0.01);
      if (e.steps && before.kind === 'steps') e.walk = null; // another flight follows, so the steps do not end here
      if (e.turn || e.walk || e.steps || (e.street && after.name)) events.push(e);
    }
    if (crossings) for (const c of route.crossed) if (['none', 'one_end', 'not_adequate'].includes(c.state)) {
      const s = starts[c.leg] ?? whole, e = events.find(e => Math.abs(e.s - s) < NEAR);
      e ? (e.ramp ||= c.state) : events.push({ s, turn: null, section: section(way, s + 0.5), street: false, walk: null, ramp: c.state });
    }
    way.events = events.sort((a, b) => a.s - b.s);
    return way;
  }

  /** What becomes different for a walker between two sections: [what, side]. The worst first. null when it is nothing worth a word. */
  function change(a, b) {
    if (b.kind) return a.kind === b.kind ? null : [b.kind];
    if (b.pair) return a.pair && a.left === b.left && a.right === b.right ? null : ['pair'];
    const [l, r] = [level(b.left), level(b.right)], where = f => { const [x, y] = [f(level(a.left), l, b.left), f(level(a.right), r, b.right)]; return x && y ? 'both' : x ? 'left' : y ? 'right' : null; };
    if (a.kind && a.kind !== 'rebuilt') return [`after_${a.kind}`];
    if (a.pair || a.kind) return l === null && r === null ? ['unknown'] : l === 0 && r === 0 ? ['none'] : ['sides'];
    let side;
    if ((side = where((was, now) => now === 0 && was !== 0))) return l === 0 && r === 0 ? ['none'] : [`${(side === 'left' ? level(a.left) : level(a.right)) === null ? 'bare' : 'ends'}_${side}`]; // what was unknown before does not end
    if ((side = where((was, now) => now !== null && was > now))) return [`narrow_${side}`];
    if (l === null && r === null && !(level(a.left) === null && level(a.right) === null)) return ['unknown'];
    if ((side = where((was, now) => was !== null && now > was))) return [`wide_${side}`];
    return where((was, now, c) => (was === null) !== (now === null) && c !== 'road') ? ['sides'] : null;
  }

  /** The point of the route after s metres, in metres. */
  function point({ line, at }, s) {
    let i = at.findIndex(v => v >= s);
    if (i < 0) i = at.length - 1;
    if (!i) return line[0];
    const t = Math.max(0, Math.min(1, (s - at[i - 1]) / (at[i] - at[i - 1])));
    return [0, 1].map(k => line[i - 1][k] + t * (line[i][k] - line[i - 1][k]));
  }
  const section = (way, s) => way.sections.find(o => o.to > s) || way.sections.at(-1);

  // ---- the walker
  /** Where along the route a point is: s metres after the start, and d metres beside it. Of two places that fit, such as where a round walk crosses its own way,
      the one closer to where the walker was wins: a metre along the route costs `weight` metres beside it. */
  function match({ line, at }, q, was, weight) {
    let best = null;
    for (let i = 1; i < line.length; i++) {
      const [a, b] = [line[i - 1], line[i]], dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy)));
      const c = [a[0] + t * dx, a[1] + t * dy], d = Math.hypot(q[0] - c[0], q[1] - c[1]), s = at[i - 1] + t * (at[i] - at[i - 1]), cost = d + weight * Math.abs(s - was);
      if (!best || cost < best.cost) best = { s, d, c, cost };
    }
    return best;
  }

  /** Takes one position after the other, in metres, with how many metres it may be wrong. It gives the state:
      vague (no directions), on, off (not at the route), back (on the route, but the other way) or end, with s and d. loop: the route ends where it starts.
      A phone between high buildings is often wrong by more than it says. How far beside the route its positions fall shows that: `rough` is their mean, and the
      more it is, the more it takes to say that somebody left the route or turned round, and beyond VAGUE there are no directions. A single position never ends the walk, because nothing brings it back. */
  function tracker(way, loop) {
    let s = 0, top = 0, low = null, off = 0, back = 0, close = 0, rough = 0, lost = false, first = true;
    return (q, wrong) => {
      if (!(wrong <= VAGUE)) return { state: 'vague', s, wrong };
      const m = match(way, q, s, first ? 0.02 : 0.2), scatter = Math.min(ROUGH, 3 * rough), far = m.d > Math.max(AWAY, wrong + 10, scatter);
      if (far) {
        off++;
        return first || off >= AGAIN ? { state: 'off', s, d: m.d, c: m.c } : { state: low === null ? 'on' : 'back', s, d: m.d, c: m.c };
      }
      (off = 0), (s = m.s), (rough += (m.d - rough) / 20);
      lost = 3 * rough > (lost ? 0.8 : 1) * VAGUE; // then the phone is as vague as one that says so
      if (first) (first = false), (top = s);
      const end = way.line.at(-1), left = way.m - s;
      const over = left <= END ? !loop || top > way.m / 2 : !loop && left <= 3 * END && Math.hypot(q[0] - end[0], q[1] - end[1]) <= HERE;
      close = over ? close + 1 : 0;
      if (close >= AGAIN && !lost) return { state: 'end', s: way.m, d: m.d, c: m.c };
      if (low === null) {
        if (s > top) top = s;
        back = top - s > Math.max(AWAY, wrong, 1.5 * scatter) ? back + 1 : 0;
        if (back >= AGAIN) low = s;
      } else if (s < low) low = s;
      else if (s - low > LOOK) (low = null), (top = s), (back = 0);
      return lost ? { state: 'vague', s, wrong: 3 * rough } : { state: low === null ? 'on' : 'back', s, d: m.d, c: m.c };
    };
  }

  /** The next event for somebody s metres along the route. One that was just passed still counts, because positions run ahead. */
  const next = (way, s) => way.events.find(e => e.s > s - 5) || null;

  // ---- the screen
  const ARROW = { left: 'M20 34V18a6 6 0 0 0-6-6H6m7-7-7 7 7 7', right: 'M14 34V18a6 6 0 0 1 6-6h8m-7-7 7 7-7 7', back: 'M26 34V14a8 8 0 0 0-16 0v12m-6-7 6 7 6-7', on: 'M17 34V5m-9 9 9-9 9 9' };
  const STYLE = `html.follow aside>:not(#follow){display:none!important}#follow [hidden]{display:none!important}#follow{font-size:18px}#follow h1{margin:4px 0 10px;font-size:18px}
#fo-next{display:grid;grid-template-columns:52px minmax(0,1fr);gap:0 14px;align-items:start}#fo-next svg{width:52px;height:56px;fill:none;stroke:var(--ink);stroke-width:5;stroke-linejoin:round}#fo-next.plain{display:block}#fo-next.plain svg{display:none}
#fo-what{font-size:28px;line-height:1.15;font-weight:800;margin:0 0 6px;text-wrap:balance;overflow-wrap:anywhere}#fo-there{margin:0;font-size:19px;line-height:1.35}
#fo-now{border-block:1px solid var(--line);padding:10px 0;margin:14px 0}#fo-now p{margin:0}#follow .b{margin:14px 0;align-items:center}#follow .tg{margin:0}#fo-say{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.fo-me{border-radius:50%;background:var(--planned);border:3px solid var(--land);box-shadow:0 0 0 2px var(--ink)}.fo-wrong{fill:var(--planned);fill-opacity:.14;stroke:var(--planned);stroke-width:1.5}.fo-to{stroke:var(--ink);stroke-width:3;stroke-dasharray:2 7;fill:none}
@media(max-width:680px){html.follow #maps{height:46vh}}`;
  let running = null;

  /** o: map, T, num, nice, spell, written, fault as the page has them; net and route of the routes, loop, sides, crossings; middle, see plan();
      again(c) gives another route from the point c to the same end, or null, paint(route) draws it, and done() puts the routes back when the walk is over. */
  function start(o) {
    running?.stop();
    const { map, T, num, nice, spell, written, fault, net, loop } = o, aside = document.querySelector('aside'), maps = document.getElementById('maps');
    if (!document.getElementById('fo-style')) document.head.insertAdjacentHTML('beforeend', `<style id="fo-style">${STYLE}</style>`);
    const box = document.createElement('section');
    (box.id = 'follow'), aside.prepend(box), document.documentElement.classList.add('follow');
    scrollTo(0, 0), (aside.scrollTop = 0);
    const metre = c => [c[0] * net.scale[0], c[1] * net.scale[1]], degree = q => [q[1] / net.scale[1], q[0] / net.scale[0]];
    const planned = route => plan(route, net.scale, o), marks = L.layerGroup().addTo(map), drawing = L.svg({ pane: 'pick' });
    let way = planned(o.route), track = tracker(way, loop), at = null, me = null, watch = null, timer, lock = null, stopped = false, held = true, sound = false, buzz = false, tone, fired = new Set(), said = '', failed = false;

    // ---- words
    const far = m => (m >= 995 ? T('km', { w: num(m / 1000, 1) }) : T('m', { w: Math.max(10, Math.round(m / 10) * 10) }));
    /** The sidewalks of a section, seen by somebody who walks along the route. */
    function tell(x) {
      if (x.kind) return T('follow.is.'+x.kind) + '.';
      const w = c => (c === 'road' ? T('follow.middle') : c == null ? T('follow.dark') : nice(c)), { left, right } = x, [l, r] = [level(left), level(right)];
      const text = x.pair ? T('follow.pair', { a: w(left), b: w(right) }) : left === right ? (left == null || left === 'road' ? T('follow.is.unknown') : left === 'none' ? T('follow.is.none') : T('follow.is.both', { w: w(left) }))
        : [l !== null && r !== null && l !== r && T(l > r ? 'follow.better_left' : 'follow.better_right'), T('follow.left', { w: w(left) }), T('follow.right', { w: w(right) })].filter(Boolean).join(' ');
      return text.replace(/\.\.(?= |$)/g, '.');
    }
    /** What happens at an event, in a few words. */
    function what(e, name) {
      const x = e.section, to = x.name ? name(x.name) : x.kind && T('follow.walk.'+x.kind), said = [];
      if (e.then) said.push(T('follow.twice.'+e.turn + '_' + e.then) + ((e.street || !x.name) && to ? `, ${to}` : ''));
      else if (e.turn) said.push(T('follow.turn.'+e.turn + ((e.street || !x.name) && to && e.turn !== 'back' ? '_into' : ''), { street: to }));
      else if (e.street && x.name) said.push(T('follow.on', { street: to }));
      else if (e.walk) said.push(T('follow.walk.'+e.walk[0]));
      if (e.steps && (x.kind !== 'steps' || (e.turn === 'back' && !x.name))) said.push(T('follow.steps'));
      if (e.ramp) said.push(T('follow.ramp.'+e.ramp));
      return said.join('. ');
    }
    /** The sidewalks after an event, unless what() has said it all. */
    const beyond = e => (e.turn || (e.street && e.section.name) ? !e.section.kind || !!e.section.name : e.walk && !['none', 'unknown', 'steps', 'ped', 'path'].includes(e.walk[0])) ? tell(e.section) : '';
    const ahead = (m, text) => (m <= HERE ? T('follow.here', { what: text }) : T('follow.in', { m: far(m), what: text }));
    /** What the page says now: {what, there, arrow, now, left, again}, with names written by name(). */
    function words(name) {
      if (failed) return { what: T('follow.refused'), over: true };
      if (!at) return { what: T('follow.looking') };
      if (at.state === 'end') return { what: T(loop ? 'follow.end_round' : 'follow.end'), there: `${way.sections.some(x => x.kind === 'steps' && x.to > way.m - END) ? `${T('follow.end_steps')} ` : ''}${T('follow.end_note')}`, over: true };
      const e = next(way, at.s), coming = e && T('follow.next', { what: what(e, name) }).replace(/\.\.$/, '.');
      if (at.state === 'lost') return { what: T('follow.lost'), there: coming };
      if (at.state === 'vague') return { what: T('follow.vague', { m: far(at.wrong) }), there: coming };
      if (at.state === 'off') return { what: T('follow.off', { m: far(at.d) }), there: T('follow.off_note'), again: true };
      const x = section(way, at.s), left = way.m - at.s, more = { left: T('follow.rest', { m: far(left) }), now: `${x.name ? T('follow.along', { street: name(x.name) }) : T('follow.now')} ${tell(x)}` };
      if (at.state === 'back') return { what: T('follow.back'), there: T('follow.back_note'), again: true, ...more };
      if (!e) return { what: T(loop ? 'follow.last_round' : 'follow.last', { m: far(left) }), arrow: 'on', ...more };
      return { what: ahead(e.s - at.s, what(e, name)), there: beyond(e), arrow: e.turn || 'on', ...more };
    }

    // ---- what is seen and heard
    function voice(text) {
      if (buzz) navigator.vibrate?.([200, 100, 200]);
      if (!sound) return;
      // only a voice that works on the device: others send the text to a company, and the names in it tell where somebody walks
      const lang = document.documentElement.lang, own = self.speechSynthesis?.getVoices().find(v => v.localService && v.lang.slice(0, 2).toLowerCase() === lang);
      if (own) {
        const u = new SpeechSynthesisUtterance(text);
        return (u.voice = own), (u.lang = own.lang), speechSynthesis.cancel(), speechSynthesis.speak(u);
      }
      const wave = tone.createOscillator(), loud = tone.createGain(), t = tone.currentTime;
      wave.connect(loud).connect(tone.destination), (wave.frequency.value = 880);
      loud.gain.setValueAtTime(0.3, t), loud.gain.exponentialRampToValueAtTime(0.001, t + 0.5), wave.start(t), wave.stop(t + 0.5);
    }
    /** Said once: to screen readers always, and aloud or by vibration when the visitor wants it. */
    function announce(key) {
      if (fired.has(key)) return;
      fired.add(key);
      const w = words(written);
      (said = [w.what, w.there].filter(Boolean).join('. ').replace(/\.\.(?= |$)/g, '.')), (box.querySelector('#fo-say').textContent = said), voice(said);
    }
    function announcements() {
      if (failed || !at) return;
      if (at.state !== 'on') {
        // each state is said again when it comes back after the route went on
        return announce(at.state);
      }
      for (const k of ['off', 'back', 'vague', 'lost']) fired.delete(k);
      const e = next(way, at.s), m = e && e.s - at.s, i = way.events.indexOf(e);
      if (!e) return announce('last');
      if (m <= HERE) fired.add(`soon ${i}`), announce(`here ${i}`);
      else if (m <= SOON && m > HERE + LOOK) announce(`soon ${i}`); // one that comes right after another is said once
      else if (m <= 1.5 * SOON && !fired.has('first')) fired.add(`soon ${i}`), announce('first');
      else announce('first');
    }
    function build() {
      box.innerHTML = `<h1 id="fo-title" tabindex="-1">${T('follow.title')}</h1><div id="fo-next"><svg viewBox="0 0 34 36" aria-hidden="true"><path/></svg><div><p id="fo-what"></p><p id="fo-there"></p></div></div><p id="fo-say" role="status"></p>
<div id="fo-now"><p id="fo-here"></p><p id="fo-left" class="s"></p></div><div class="b"><button id="fo-again">${T('follow.again')}</button><button id="fo-me">${T('follow.me')}</button></div><p id="fo-msg" class="s" role="status"></p>
<div class="b"><button id="fo-stop"></button><span class="b tg" role="group" aria-label="${T('follow.signals')}"><button id="fo-sound" aria-pressed="${sound}">${T('follow.sound')}</button><button id="fo-buzz" aria-pressed="${buzz}">${T('follow.buzz')}</button></span></div><p class="s" id="fo-care">${T('follow.care')}${o.crossings ? ` ${T('follow.care_ramps')}` : ''}</p>`;
      const $ = i => box.querySelector(`#fo-${i}`);
      ($('buzz').hidden = !navigator.vibrate), ($('stop').onclick = () => stop(true));
      $('me').onclick = () => { held = true; follow(true), show(), $('title').focus({ preventScroll: true }); };
      $('sound').onclick = e => {
        sound = !sound;
        e.currentTarget.setAttribute('aria-pressed', sound);
        // a phone allows sound only from a press on, so the first one comes now
        if (sound) (tone ||= new AudioContext()).resume(), voice(T('follow.sound_on'));
        else self.speechSynthesis?.cancel();
      };
      $('buzz').onclick = e => ((buzz = !buzz), e.currentTarget.setAttribute('aria-pressed', buzz), buzz && navigator.vibrate(200));
      $('again').onclick = () => {
        const route = me && o.again(me.c);
        if (!route) return ($('msg').textContent = T('follow.no_way'));
        ($('msg').textContent = ''), (way = planned(route)), (track = tracker(way, false)), (fired = new Set());
        o.paint(route), (at = track(metre(me.c), me.wrong)), follow(), show(), announcements(), $('title').focus({ preventScroll: true });
      };
    }
    function show() {
      const $ = i => box.querySelector(`#fo-${i}`), w = words(spell), put = (i, html) => { const e = $(i); html = html.replace(/(\d) (?=[mkμχ])/g, '$1\u00a0'); if (e.innerHTML !== html) e.innerHTML = html; e.hidden = !html; };
      put('what', w.what), put('there', w.there || ''), put('here', w.now || ''), put('left', w.left || '');
      $('next').classList.toggle('plain', !w.arrow), w.arrow && $('next').querySelector('path').setAttribute('d', ARROW[w.arrow]);
      ($('now').hidden = !w.now), ($('again').hidden = !w.again || !me), ($('me').hidden = held || !me || !!w.over);
      ($('stop').textContent = T(w.over ? 'follow.close' : 'follow.stop')), ($('care').hidden = !!w.over), ($('sound').parentNode.hidden = !!w.over);
    }
    /** Your position is drawn where the phone says, never moved onto a street or a sidewalk. */
    function follow(jump) {
      marks.clearLayers();
      if (!me) return;
      const here = [me.c[1], me.c[0]];
      L.circle(here, { radius: me.wrong, renderer: drawing, pane: 'pick', interactive: false, className: 'fo-wrong' }).addTo(marks);
      if (at?.state === 'off') L.polyline([here, degree(at.c)], { renderer: drawing, pane: 'pick', interactive: false, className: 'fo-to' }).addTo(marks);
      L.marker(here, { pane: 'pick', interactive: false, keyboard: false, icon: L.divIcon({ className: 'fo-me', iconSize: [22, 22] }) }).addTo(marks);
      if (held) map.setView(here, jump ? Math.max(18, map.getZoom()) : map.getZoom(), { animate: false });
    }

    // ---- the position
    let heard; // when the last position came
    const lose = () => { at = { s: 0, ...at, state: 'lost' }; show(), announcements(); };
    const silent = () => { clearTimeout(timer), (heard = Date.now()), (timer = setTimeout(lose, SILENT * 1000)); };
    function moved({ coords: c }) {
      if (stopped || failed) return;
      const first = !me;
      (me = { c: [c.longitude, c.latitude], wrong: c.accuracy }), (at = track(metre(me.c), me.wrong)), silent();
      follow(first), show(), announcements();
      if (at.state === 'end') rest();
    }
    function trouble(e) {
      if (stopped || e.code !== 1) return; // without a position for now: the clock above says so, and the phone goes on looking
      (failed = true), rest(), show(), (box.querySelector('#fo-say').textContent = T('follow.refused'));
    }
    const awake = () => {
      if (stopped || document.hidden) return;
      // a phone that was in a pocket stops the clock above, and what the page said then is about another place
      if (Date.now() - heard > SILENT * 1000) lose();
      navigator.wakeLock?.request('screen').then(l => (stopped || failed || at?.state === 'end' ? l.release() : (lock = l)), () => {}); // the walk works without it
    };
    /** No position is asked for any more. What the page says stays until the visitor closes it. */
    function rest() {
      navigator.geolocation.clearWatch(watch), clearTimeout(timer), lock?.release(), (lock = null);
      document.removeEventListener('visibilitychange', awake);
    }
    // the map may still be flying to the whole route when the guide starts, and lands after the first position. After a zoom of the visitor the position is in the middle again
    const began = Date.now(), landed = () => { if (held) follow(Date.now() - began < 1000); };
    const drag = () => { held = false; show(); };
    const quiet = e => { if (!e.target.closest('.leaflet-control')) e.stopPropagation(); }; // a street that is pressed by mistake opens nothing while walking
    function stop(back) {
      if (stopped) return;
      rest(), (stopped = true), (running = null), self.speechSynthesis?.cancel(), tone?.close(), marks.remove(), drawing.remove(), box.remove();
      map.off({ dragstart: drag, zoomend: landed }), maps.removeEventListener('click', quiet, true), document.documentElement.classList.remove('follow'), map.invalidateSize(false);
      if (back) o.done();
    }

    build(), show(), map.invalidateSize(false), map.on({ dragstart: drag, zoomend: landed }), maps.addEventListener('click', quiet, true);
    box.querySelector('#fo-title').focus({ preventScroll: true });
    (watch = navigator.geolocation.watchPosition(e => { try { moved(e); } catch (x) { fault(x, 'following a route'); stop(true); } }, trouble, { enableHighAccuracy: true, maximumAge: 0, timeout: SILENT * 1000 }));
    silent(), awake(), document.addEventListener('visibilitychange', awake);
    return (running = { stop, relabel() { build(), show(); }, shown: () => ({ ...way, line: way.line.map(q => degree(q).reverse()) }) });
  }
  return { VAGUE, AWAY, AGAIN, SOON, HERE, END, level, plan, change, tracker, next, section, start, /** The route that is followed, with its line as [lon, lat]. */ shown: () => running?.shown() };
})();
