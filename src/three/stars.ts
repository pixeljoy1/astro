// Star catalogues measured from the photographs: 10 bytes each (u, v from -1 to 2, radius in picture widths, peak, colour).
export type Stars = { n: number; pos: Float32Array; col: Float32Array };
export async function loadStars(url: string, cap = 1e9): Promise<Stars> {
  const v = new DataView(await fetch(url).then((r) => { if (!r.ok) throw new Error(url); return r.arrayBuffer(); })), n = Math.min(cap, v.byteLength / 10), pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const o = i * 10, l = v.getUint8(o + 6) / 255; pos.set([(v.getUint16(o, true) / 65535) * 3 - 1, (v.getUint16(o + 2, true) / 65535) * 3 - 1, (v.getUint16(o + 4, true) / 65535) * 0.02], i * 3); col.set([1, 2, 3].map((k) => (v.getUint8(o + 6 + k) / 255) * l), i * 3); }
  return { n, pos, col };
}
// One soft star: bright core, thin halo. r = 0 at the centre, 1 at the edge of the sprite, which is eight star radii wide.
export const GLOW = 'float glow(float r){ return smoothstep(.34, .06, r) + .16 * pow(max(0., 1. - r), 3.); }';
