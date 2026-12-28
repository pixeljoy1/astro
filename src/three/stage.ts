// Shared scroll stage: page scroll drives progress 0..n-1, with buttons, slider, play and text panels.
export function stage(root: HTMLElement, draw: (p: number, dt: number) => boolean) {
  const $ = <T extends HTMLElement>(q: string) => [...root.querySelectorAll<T>(q)], panels = $('.jp'), LAST = panels.length - 1, range = root.querySelector('input')!, play = $<HTMLButtonElement>('[data-j=play]')[0], still = matchMedia('(prefers-reduced-motion:reduce)').matches, cv = root.querySelector('canvas')!;
  let goal = 0, prog = -1, tour = false, seen = false, q = false, last = 0, dirty = 4, act = -1;
  const span = () => root.offsetHeight - innerHeight, top = () => root.getBoundingClientRect().top + scrollY, wake = () => { if (seen && !q) { q = true; requestAnimationFrame(tick); } }, poke = () => { dirty = 4; wake(); };
  const stop = () => { tour = false; play.textContent = 'Play'; play.setAttribute('aria-pressed', 'false'); }, seek = (p: number, soft = true) => scrollTo({ top: top() + (Math.min(LAST, Math.max(0, p)) / LAST) * span(), behavior: soft && !still ? 'smooth' : 'instant' });
  const read = () => { const g = Math.min(LAST, Math.max(0, (-root.getBoundingClientRect().top / span()) * LAST)); if (g !== goal) { goal = g; poke(); } };
  function tick(now: number) { q = false; if (!seen) return; const dt = Math.min(0.05, (now - last) / 1000 || 0.016); last = now;
    if (tour) { const n = goal + dt / 5; scrollTo({ top: top() + (Math.min(LAST, n) / LAST) * span() + 0.5, behavior: 'instant' }); if (n >= LAST) stop(); }
    const aim = still ? Math.round(goal) : goal; if (prog < 0 || still) prog = aim; else prog += (aim - prog) * (1 - Math.exp(-dt * 6)); if (Math.abs(aim - prog) > 0.0004) dirty = 4;
    const more = draw(prog, dt), c = Math.round(prog), rest = Math.abs(prog - c) < 0.36; panels.forEach((p, i) => p.classList.toggle('on', i === c && rest)); if (c !== act) { act = c; range.setAttribute('aria-valuetext', `Part ${c + 1} of ${LAST + 1}`); } if (document.activeElement !== range || Math.abs(+range.value - goal) > 0.02) range.value = String(goal);
    if (--dirty > 0 || tour || more) wake(); }
  addEventListener('scroll', read, { passive: true }); addEventListener('wheel', stop, { passive: true }); cv.addEventListener('pointerdown', stop); range.addEventListener('input', () => { stop(); seek(+range.value, false); }); if (still) play.hidden = true;
  play.addEventListener('click', () => { if (tour) return stop(); if (goal > LAST - 0.05) seek(0, false); tour = true; play.textContent = 'Pause'; play.setAttribute('aria-pressed', 'true'); wake(); });
  $('[data-j=prev]')[0].addEventListener('click', () => { stop(); seek(Math.round(goal) - 1); }); $('[data-j=next]')[0].addEventListener('click', () => { stop(); seek(Math.round(goal) + 1); });
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { read(); poke(); } else stop(); }).observe(cv); new ResizeObserver(poke).observe(cv); root.classList.add('ready'); return { poke, still };
}
