// Playing with friends. On claude.ai the page's own live room carries the messages. On a computer
// at home two tabs of one browser find each other. Without either, the computer's lines play.
// A link: { me, set(state), peers() -> [{ id, state, age }], leave() }. Everything heard is untrusted.
let room;
const roomOnce = () => (room ??= (async () => {
  try { return (await window.claude?.use?.('room')) || null; } catch { return null; }
})());

function tabs(name) {
  const ch = new BroadcastChannel('parade-' + name), me = Math.random().toString(36).slice(2, 10), seen = new Map();
  ch.onmessage = ({ data }) => {
    if (data.bye) seen.delete(data.id);
    else seen.set(data.id, { id: data.id, state: data.state, at: performance.now() });
  };
  const bye = () => ch.postMessage({ id: me, bye: 1 });
  addEventListener('pagehide', bye);
  return {
    me, live: true,
    set: (state) => ch.postMessage({ id: me, state }),
    peers: () => [...seen.values()].map((p) => ({ id: p.id, state: p.state, age: (performance.now() - p.at) / 1000 })).filter((p) => p.age < 6),
    leave() { bye(); ch.close(); },
  };
}

roomOnce();
export async function join(name, onLost = () => {}) {
  // no answer can take a minute, and nobody waits that long to play
  const lobby = await Promise.race([roomOnce(), new Promise((ok) => setTimeout(ok, 3000))]);
  if (!lobby) {
    if (window.claude || !('BroadcastChannel' in window)) return null;
    const t = tabs(name);
    await new Promise((ok) => setTimeout(ok, 350)); // hear who is there
    return t;
  }
  let r;
  try { r = await lobby.join(name); } catch { return null; }
  const off = r.onConnection(() => {}, onLost);
  const mine = () => r.peers().find((p) => p.sameTab);
  // the platform answers within a second or two with who is here
  for (let i = 0; i < 20 && !mine(); i++) await new Promise((ok) => setTimeout(ok, 100));
  await new Promise((ok) => setTimeout(ok, 700));
  return {
    get me() { return mine()?.peer ?? 'me'; },
    get live() { return r.connected(); },
    set: (state) => { r.presence({ g: state }).catch(() => {}); },
    peers: () => r.peers().filter((p) => !p.sameTab && p.kind === 'viewer' && p.presence?.g && typeof p.presence.g === 'object')
      .map((p) => ({ id: p.peer, state: p.presence.g, age: Math.max(0, Date.now() - p.updatedAt) / 1000 })),
    leave() { off(); r.leave().catch(() => {}); },
  };
}
