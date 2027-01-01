// How each nebula is shaped in 3D: its distance, the depth range shown, and the interpreted body of the gas.
export type Shape = { ly: number; near: number; far: number; c: [number, number]; r: number; shell: number; thick: number; relief: number; gain: number; tilt: number };
export const SHAPES: Record<string, Shape> = {
  rosette: { ly: 4700, near: 400, far: 16000, c: [0.52, 0.5], r: 0.42, shell: 0.3, thick: 0.05, relief: 0.2, gain: 1.15, tilt: 0 },
  ic1805: { ly: 7000, near: 400, far: 20000, c: [0.46, 0.5], r: 0.48, shell: 0.22, thick: 0.05, relief: 0.24, gain: 1.15, tilt: 0 },
  ngc1499: { ly: 1000, near: 150, far: 7000, c: [0.6, 0.5], r: 0.6, shell: 0.06, thick: 0.055, relief: 0.34, gain: 1.2, tilt: 0.25 },
  ic434: { ly: 1300, near: 130, far: 14000, c: [0.52, 0.42], r: 0.55, shell: 0.06, thick: 0.05, relief: 0.32, gain: 1.35, tilt: 0.1 },
  ic410: { ly: 12000, near: 500, far: 30000, c: [0.545, 0.515], r: 0.34, shell: 0.3, thick: 0.05, relief: 0.2, gain: 1.15, tilt: 0 },
  m42: { ly: 1350, near: 130, far: 12000, c: [0.57, 0.49], r: 0.44, shell: 0.14, thick: 0.05, relief: 0.3, gain: 1.0, tilt: 0.1 },
  m45: { ly: 442, near: 100, far: 4000, c: [0.52, 0.5], r: 0.4, shell: 0.05, thick: 0.05, relief: 0.26, gain: 1.5, tilt: 0.1 },
};
