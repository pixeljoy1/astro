// Two-finger zoom for every 3D view, in step with its + and − buttons.
// by(k) works like a button press: k below 1 moves closer, above 1 moves away. Each view keeps its own near and far limits.
const SOFT = 0.55, STEP = 0.035; // fingers twice as far apart give about one and a half times closer; never more than 3.5% in one move
export function pinch(el: HTMLElement, by: (k: number) => void, begin = () => {}) {
  const P = { on: false }; let gap = 0;
  const two = (e: TouchEvent) => { const t = [...e.touches].filter((q) => el.contains(q.target as Node)); return t.length === 2 ? Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY) : 0; };
  const soft = (k: number) => by(Math.min(1 + STEP, Math.max(1 - STEP, k)));
  el.addEventListener('touchstart', (e) => { const g = two(e); gap = g; if (!g) return; if (e.cancelable) e.preventDefault(); P.on = true; begin(); }, { passive: false });
  el.addEventListener('touchmove', (e) => { if (!P.on) return; if (e.cancelable) e.preventDefault(); const g = two(e); if (!g || !gap || Math.abs(g - gap) < 1) return; soft(Math.pow(gap / Math.max(g, 1), SOFT)); gap = g; }, { passive: false });
  const end = (e: TouchEvent) => { gap = two(e); if (!e.touches.length) P.on = false; }; // one finger left: wait for it, so the picture does not jump
  el.addEventListener('touchend', end); el.addEventListener('touchcancel', end);
  el.addEventListener('gesturestart', (e) => e.preventDefault()); // Safari would zoom the whole page
  el.addEventListener('wheel', (e) => { if (!e.ctrlKey) return; e.preventDefault(); begin(); soft(Math.exp(e.deltaY * 0.004)); }, { passive: false }); // a pinch on a laptop trackpad
  return P;
}
