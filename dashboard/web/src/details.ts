import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import type {Geom} from './simulation';
import type {Surfaces} from './surfaces';

/* What a part looks like close up: bolts, bearings, treads. It is only drawn. The simulation knows
   nothing of it, and nothing here changes where a part is, how big it is or what it weighs.
   Everything is in metres, in the axes of the part that carries it. */

type Place = [number, number, number];
type Axis = 'x' | 'y' | 'z';

/** Something drawn on a part, and which way it goes when the system is taken apart. */
export type Detail = {mesh: THREE.Mesh; lift: THREE.Vector3};

const tube = (radius: number, length: number, axis: Axis = 'z', sides = 32) => {
  const shape = new THREE.CylinderGeometry(radius, radius, length, sides);
  if (axis === 'x') shape.rotateZ(Math.PI / 2);
  if (axis === 'z') shape.rotateX(Math.PI / 2);
  return shape;
};
const block = (w: number, d: number, h: number) =>
  new RoundedBoxGeometry(w, d, h, 2, Math.min(w, d, h) * 0.18);

/** A flat part with round corners and a small bevel, as if cut from sheet. */
export function sheet(w: number, d: number, h: number, corner: number) {
  const x = w / 2;
  const y = d / 2;
  const bevel = h * 0.18;
  const outline = new THREE.Shape();
  outline.moveTo(-x + corner, -y).lineTo(x - corner, -y).absarc(x - corner, -y + corner, corner, -Math.PI / 2, 0);
  outline.lineTo(x, y - corner).absarc(x - corner, y - corner, corner, 0, Math.PI / 2);
  outline.lineTo(-x + corner, y).absarc(-x + corner, y - corner, corner, Math.PI / 2, Math.PI);
  outline.lineTo(-x, -y + corner).absarc(-x + corner, -y + corner, corner, Math.PI, 1.5 * Math.PI);
  const shape = new THREE.ExtrudeGeometry(outline, {
    depth: h - 2 * bevel, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 2, curveSegments: 8,
  }).translate(0, 0, bevel - h / 2);
  // Pictures cover the part once. By itself this shape would lay them out in metres.
  const {position, uv} = shape.attributes;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, position.getX(i) / w + 0.5, position.getY(i) / d + 0.5);
  return shape;
}

/** A tyre: round shoulders, and blocks of tread that end exactly at its radius. */
export function tyre(radius: number, half: number) {
  const inner = radius * 0.955;
  const profile = [
    [radius * 0.62, -half], [inner - half * 0.35, -half], [inner - half * 0.08, -half * 0.88], [inner, -half * 0.62],
    [inner, half * 0.62], [inner - half * 0.08, half * 0.88], [inner - half * 0.35, half], [radius * 0.62, half],
  ].map(([r, z]) => new THREE.Vector2(r, z));
  const shapes: THREE.BufferGeometry[] = [new THREE.LatheGeometry(profile, 64).rotateX(Math.PI / 2)];
  const count = 30;
  for (let i = 0; i < count; i++) {
    for (const side of [-1, 1]) {
      const lug = new THREE.BoxGeometry(radius * 0.09, radius * 0.13, half * 0.82);
      lug.translate(radius - radius * 0.045, 0, side * half * 0.44);
      shapes.push(lug.rotateZ(((i + (side > 0 ? 0.5 : 0)) * 2 * Math.PI) / count));
    }
  }
  return mergeGeometries(shapes);
}

class Kit {
  readonly made: Detail[] = [];

  constructor(readonly on: Surfaces) {}

  /** Several shapes of one material become one mesh, so that a bolt costs next to nothing. */
  add(material: THREE.Material, shapes: THREE.BufferGeometry[], lift: Place = [0, 0, 0]) {
    const plain = shapes.map(shape => (shape.index ? shape.toNonIndexed() : shape));
    const mesh = new THREE.Mesh(mergeGeometries(plain), material);
    new Set([...shapes, ...plain]).forEach(shape => shape.dispose());
    mesh.castShadow = mesh.receiveShadow = true;
    this.made.push({mesh, lift: new THREE.Vector3(...lift)});
    return mesh;
  }

  /** Socket screws: a head with a dark recess. */
  screws(radius: number, axis: Axis, places: Place[], lift: Place = [0, 0, 0]) {
    const height = radius * 0.9;
    const out = new THREE.Vector3(axis === 'x' ? 1 : 0, axis === 'y' ? 1 : 0, axis === 'z' ? 1 : 0);
    this.add(this.on.metal, places.map(at => tube(radius, height, axis, 20).translate(...at)), lift);
    const holes = places.flatMap(at => [1, -1].map(side =>
      tube(radius * 0.5, height * 0.1, axis, 6).translate(...at).translate(
        ...out.clone().multiplyScalar((side * height) / 2).toArray(),
      )));
    this.add(this.on.dark, holes, lift);
  }
}

const four = (x: number, y: number, z: number): Place[] => [[x, y, z], [-x, y, z], [x, -y, z], [-x, -y, z]];
const ring = (count: number, radius: number, z: number, turn = 0): Place[] =>
  Array.from({length: count}, (_, i) => {
    const angle = turn + (i * 2 * Math.PI) / count;
    return [radius * Math.cos(angle), radius * Math.sin(angle), z];
  });

type Draw = (kit: Kit, size: Place, geom: Geom) => void;

const cart: Draw = (kit, [a, b, c]) => {
  const {on} = kit;
  // Bushings where the rail goes through, a lid, and the bearing that the pole hangs on.
  kit.add(on.dark, [-1, 1].map(side => tube(0.019, 0.012, 'x').translate(side * (a + 0.004), 0, 0)));
  kit.add(on.metal, [-1, 1].map(side => tube(0.0145, 0.016, 'x').translate(side * (a + 0.005), 0, 0)));
  kit.add(on.dark, [sheet(1.7 * a, 1.6 * b, 0.005, 0.006).translate(0, 0, c + 0.0025)], [0, 0, 0.05]);
  kit.screws(0.0035, 'z', four(0.74 * a, 0.62 * b, c + 0.006), [0, 0, 0.09]);
  kit.add(on.metal, [tube(0.024, 0.006, 'y').translate(0, -b - 0.003, 0)], [0, -0.03, 0]);
  kit.screws(0.0028, 'y', ring(6, 0.0195, 0).map(([x, z]) => [x, -b - 0.0065, z]), [0, -0.05, 0]);
};

/** A pole or a rod. Its hinge is at +b, because MuJoCo points a capsule from its second end to its first. */
const pole = (hasHub: boolean): Draw => (kit, [a, b]) => {
  const {on} = kit;
  kit.add(on.metal, [tube(1.45 * a, 0.024, 'z').translate(0, 0, b - 0.026)]);
  // A mark every 0.1 m from the hinge.
  const marks = [];
  for (let along = 0.1; along < 2 * b - 0.02; along += 0.1) marks.push(tube(1.03 * a, 0.0025).translate(0, 0, b - along));
  if (marks.length) kit.add(on.white, marks);
  kit.add(on.dark, [tube(1.18 * a, 0.014).translate(0, 0, -b + 0.002)]);
  if (!hasHub) return;
  kit.add(on.metal, [tube(1.75 * a, 0.028, 'y').translate(0, 0, b)]);
  kit.screws(0.0062, 'y', [[0, -0.0155, b], [0, 0.0155, b]]);
};

const hinge: Draw = (kit, [a, b]) => {
  kit.add(kit.on.metal, [tube(0.72 * a, 2 * b + 0.004)]);
  kit.screws(0.36 * a, 'z', [[0, 0, b + 0.003], [0, 0, -b - 0.003]]);
};

const bumper: Draw = (kit, [a], geom) => {
  const inward = -Math.sign(geom.pos[0]);
  kit.add(kit.on.rubber, [tube(0.02, 0.006, 'x').translate(inward * (a - 0.001), 0, 0)]);
};

const wheelHub: Draw = (kit, [a, b]) => {
  const {on} = kit;
  kit.add(on.metal, [
    new THREE.TorusGeometry(0.98 * a, 0.0016, 10, 48).translate(0, 0, b),
    new THREE.TorusGeometry(0.98 * a, 0.0016, 10, 48).translate(0, 0, -b),
  ]);
  kit.add(on.metal, [tube(0.27 * a, 2 * b + 0.005, 'z', 6)]);
  kit.add(on.brass, ring(4, 0.6 * a, 0, Math.PI / 4).map(at => tube(0.0016, 2 * b + 0.002, 'z', 12).translate(...at)));
};

const motor: Draw = (kit, [a, b]) => {
  kit.add(kit.on.dark, [tube(1.03 * a, 0.35 * b)]);
  kit.add(kit.on.brass, [tube(1.02 * a, 0.12 * b).translate(0, 0, 0.62 * b), tube(1.02 * a, 0.12 * b).translate(0, 0, -0.62 * b)]);
};

const deck: Draw = (kit, [a, b, c], geom) => {
  // The nuts that hold the four posts. The middle deck has posts going straight through it.
  if (geom.name === 'plate_middle') return;
  const side = geom.name === 'plate_top' ? 1 : -1;
  kit.screws(0.0045, 'z', four(0.026, 0.05, side * (c + 0.002)), [0, 0, side * 0.012]);
  if (side < 0) return;
  const slots = [-1, 0, 1].map(i => sheet(1.05 * a, 0.0045, 0.0006, 0.0022).translate(-0.004, i * 0.24 * b, c));
  kit.add(kit.on.dark, slots);
};

const board: Draw = (kit, [a, b, c]) => {
  const {on} = kit;
  const pins: THREE.BufferGeometry[] = [];
  for (const side of [-1, 1]) for (let i = 0; i < 12; i++) {
    pins.push(new THREE.BoxGeometry(0.0009, 0.0009, 0.008).translate(side * 0.84 * a, (i - 5.5) * 0.0052, c + 0.004));
  }
  kit.add(on.brass, pins, [0, 0, 0.01]);
  kit.add(on.dark, [-1, 1].map(side => new THREE.BoxGeometry(0.0034, 0.063, 0.003).translate(side * 0.84 * a, 0, c + 0.0015)), [0, 0, 0.006]);
  kit.add(on.metal, [block(0.009, 0.0075, 0.0034).translate(0, -b + 0.003, c + 0.0017)], [0, -0.008, 0.006]);
  const small = [[-0.013, -0.012], [-0.013, -0.02], [0.013, -0.014], [0.012, 0.03], [-0.012, 0.032], [0.004, -0.026]];
  kit.add(on.dark, small.map(([x, y], i) =>
    new THREE.BoxGeometry(i % 2 ? 0.0024 : 0.004, i % 2 ? 0.004 : 0.0024, 0.0014).translate(x, y, c + 0.0007)), [0, 0, 0.004]);
};

const battery: Draw = (kit, [a, b, c]) => {
  const {on} = kit;
  kit.add(on.white, [new RoundedBoxGeometry(2 * a + 0.0006, 0.5 * b, 2 * c + 0.0006, 2, 0.003)]);
  kit.add(on.dark, [new RoundedBoxGeometry(2 * a + 0.0008, 0.05 * b, 2 * c + 0.0008, 2, 0.003).translate(0, 0.17 * b, 0)]);
  // Two leads, round the edge of the deck and down to the board.
  for (const [color, x] of [['#c62f2f', 0.005], ['#23272c', -0.001]] as const) {
    const path = new THREE.CatmullRomCurve3([
      new THREE.Vector3(x, b - 0.002, 0.002), new THREE.Vector3(x, b + 0.012, 0), new THREE.Vector3(x, b + 0.0165, -0.017),
      new THREE.Vector3(x, b + 0.013, -0.036), new THREE.Vector3(x, b - 0.005, -0.0435),
    ]);
    kit.add(on.paint(color), [new THREE.TubeGeometry(path, 32, 0.0013, 8)]);
  }
};

const base: Draw = (kit, [a, b, c]) => kit.screws(0.005, 'z', four(0.82 * a, 0.82 * b, c + 0.002), [0, 0, 0.02]);

const plate: Draw = (kit, [a, b, c]) => {
  // Flush with the top, so that the ball could roll over them.
  kit.add(kit.on.metal, four(0.94 * a, 0.94 * b, c).map(at => tube(0.0042, 0.0004).translate(...at)));
  kit.add(kit.on.metal, [tube(0.016, 0.006).translate(0, 0, -c - 0.003)], [0, 0, -0.01]);
};

const servo = (axis: 'x' | 'y'): Draw => (kit, [a, b, c]) => {
  const {on} = kit;
  // Along y the first servo turns its arm, along x the second. Both shafts point at the middle.
  const put = (shape: THREE.BufferGeometry, out: number, side: number, up: number) =>
    shape.translate(axis === 'y' ? side : out, axis === 'y' ? out : side, up);
  const thick = axis === 'y' ? b : a;
  const wide = axis === 'y' ? a : b;
  const ear = axis === 'y' ? block(2 * wide + 0.016, 0.009, 0.003) : block(0.009, 2 * wide + 0.016, 0.003);
  kit.add(on.dark, [ear.translate(0, 0, 0.35 * c)]);
  kit.add(on.brass, [put(tube(0.0062, 0.006, axis), thick + 0.002, 0, 0.018)]);
  kit.add(on.white, [put(tube(0.0085, 0.0025, axis), thick + 0.006, 0, 0.018)]);
  const label = axis === 'y' ? new THREE.BoxGeometry(1.4 * wide, 0.0005, 0.9 * c) : new THREE.BoxGeometry(0.0005, 1.4 * wide, 0.9 * c);
  kit.add(on.white, [put(label, -thick, 0, -0.25 * c)]);
};

const link: Draw = (kit, [a, b]) =>
  void kit.add(kit.on.metal, [b, -b].map(z => new THREE.SphereGeometry(1.45 * a, 20, 14).translate(0, 0, z)));

/** An omni wheel: rollers around its rim, which let it slide sideways. */
const omniWheel: Draw = (kit, [a, b]) => {
  const count = 12;
  const radius = 0.15 * a;
  const rollers = Array.from({length: count}, (_, i) =>
    new THREE.CapsuleGeometry(radius, 0.2 * a, 6, 14).translate(a - radius, 0, (i % 2 ? 1 : -1) * 0.42 * b)
      .rotateZ((i * 2 * Math.PI) / count));
  kit.add(kit.on.rubber, rollers);
};

const disc: Draw = (kit, [a, b]) => {
  kit.screws(0.0065, 'z', ring(3, 0.12, b + 0.002, Math.PI / 6 + Math.PI), [0, 0, 0.01]);
  kit.add(kit.on.metal, [new THREE.TorusGeometry(a - 0.0005, 0.0017, 10, 72)]);
};

const can: Draw = (kit, [a, b]) => {
  const bands = [0.86, -0.86].map(at => tube(1.012 * a, 0.09 * b, 'z', 48).translate(0, 0, at * b));
  kit.add(kit.on.dark, bands);
};

const torso: Draw = (kit, [a, b], geom) => {
  can(kit, [a, b, 0], geom);
  // Cooling slots, all the way round.
  const slots = ring(24, a, 0).map(([x, y], i) => new THREE.BoxGeometry(0.003, 0.0055, 0.85 * b)
    .rotateZ((i * 2 * Math.PI) / 24).translate(x, y, 0));
  kit.add(kit.on.dark, slots);
};

const head: Draw = (kit, [a, b, c]) => {
  // A visor across the front, which is -y, and an ear on each side.
  const wide = 1.9;
  const visor = new THREE.SphereGeometry(1, 40, 20, 0, wide, 1.02, 0.92).rotateX(Math.PI / 2);
  visor.rotateZ(-1.5 * Math.PI - wide / 2);
  kit.add(kit.on.glass, [visor.scale(1.02 * a, 1.02 * b, 1.02 * c)], [0, -0.03, 0]);
  kit.add(kit.on.dark, [-1, 1].map(side => tube(0.02, 0.01, 'x').translate(side * a, 0, 0)));
  kit.add(kit.on.metal, [-1, 1].map(side => tube(0.012, 0.014, 'x').translate(side * a, 0, 0)));
};

function drawing(system: string, geom: Geom): Draw | undefined {
  const {name, shape, size: [a, b]} = geom;
  if (geom.rgba[3] === 0) return;
  if (name === 'cart') return cart;
  if (name === 'pole') return pole(true);
  if (/^rod[12]$/.test(name)) return pole(false);
  if (/^hinge/.test(name)) return hinge;
  if (/^stop_/.test(name)) return bumper;
  if (/_hub$/.test(name)) return wheelHub;
  if (/^motor_/.test(name)) return motor;
  if (/^plate_/.test(name)) return deck;
  if (name === 'board') return board;
  if (name === 'battery') return battery;
  if (name === 'base') return base;
  if (name === 'plate') return plate;
  if (name === 'servo_x') return servo('y');
  if (name === 'servo_y') return servo('x');
  if (/^(arm|rod)_[xy]$/.test(name)) return link;
  if (/^wheel_\d/.test(name)) return omniWheel;
  if (name === 'torso') return torso;
  if (name === 'head') return head;
  if (system === 'ballbot' && shape === 'cylinder' && !name) {
    if (b < 0.01) return disc;
    if (a > 0.05) return can;
  }
}

export function detailsOf(system: string, geom: Geom, surfaces: Surfaces) {
  const kit = new Kit(surfaces);
  drawing(system, geom)?.(kit, geom.size, geom);
  return kit.made;
}

/** Parts that shine while the simulation runs: the robot's light and the ballbot's eyes. */
export const isLamp = (system: string, {name, shape, size, rgba}: Geom) =>
  name === 'light' || (system === 'ballbot' && shape === 'sphere' && !name && size[0] < 0.0135 && rgba[0] < 0.5);
