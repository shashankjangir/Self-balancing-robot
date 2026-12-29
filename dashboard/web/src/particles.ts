import * as THREE from 'three';
import {
  ApplyForce, BatchedRenderer, ColorOverLife, ConstantColor, ConstantValue, Gradient, HemisphereEmitter, IntervalValue,
  LimitSpeedOverLife, ParticleSystem, PiecewiseBezier, Bezier, PointEmitter, RenderMode, SizeOverLife, Vector3, Vector4,
} from 'three.quarks';
import type {Look} from './look';
import type {Frame, Geom, Scene} from './simulation';

const PATH_LIFE = 3; // s of simulated time that the path stays
const PATH_STEP = 0.008; // of the width of the view, between two dots
const QUIET = 0.25; // m/s; slower hits raise nothing
const REST = 0.15; // s between two puffs of the same part

/** A soft round dot. */
function dot(softness: number) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const c = canvas.getContext('2d')!;
  const fade = c.createRadialGradient(32, 32, 32 * (1 - softness), 32, 32, 32);
  fade.addColorStop(0, '#ffffff');
  fade.addColorStop(1, '#ffffff00');
  c.fillStyle = fade;
  c.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(canvas);
}

const fading = (most: number) => new ColorOverLife(
  new Gradient([[new Vector3(1, 1, 1), 0]], [[most, 0], [most * 0.8, 0.4], [0, 1]]),
);
const sizing = (from: number, to: number) =>
  new SizeOverLife(new PiecewiseBezier([[new Bezier(from, from + (to - from) * 0.6, to, to), 0]]));

/** Half the height that a part takes up as it lies now. */
function halfHeight({shape, size: [a, b, c], quat: [w, x, y, z]}: Geom) {
  const rx = Math.abs(2 * (x * z - w * y));
  const ry = Math.abs(2 * (y * z + w * x));
  const rz = Math.abs(w * w - x * x - y * y + z * z);
  if (shape === 'box') return rx * a + ry * b + rz * c;
  if (shape === 'cylinder') return a * Math.sqrt(Math.max(0, 1 - rz * rz)) + rz * b;
  if (shape === 'capsule') return a + rz * b;
  if (shape === 'ellipsoid') return Math.hypot(rx * a, ry * b, rz * c);
  return a;
}

/** The far end of a rod. MuJoCo points a capsule from its far end to its hinge. */
function tip({pos, quat: [w, x, y, z], size}: Geom) {
  return new THREE.Vector3(0, 0, -size[1]).applyQuaternion(new THREE.Quaternion(x, y, z, w)).add(new THREE.Vector3(...pos));
}

/** The point whose path is drawn, and the part that lends it its colour. */
function tracer(scene: Scene, geoms: Geom[]): {color: Geom; at: (geoms: Geom[]) => THREE.Vector3} | null {
  const index = (name: string) => geoms.findIndex(g => g.name === name);
  const pole = Math.max(index('pole'), index('rod2'));
  if (pole >= 0) return {color: geoms[pole], at: now => tip(now[pole])};
  const ball = index('ball');
  if (ball >= 0) {
    // Where it touches what it rolls on. The plate of the ball and plate is nearly level.
    return {color: geoms[ball], at: ({[ball]: {pos: [x, y, z], size}}) => new THREE.Vector3(x, y, z - 0.96 * size[0])};
  }
  const [left, right] = [index('left_tyre'), index('right_tyre')];
  if (left < 0 || right < 0) return null;
  return {
    color: geoms[index('plate_low')] ?? geoms[left],
    at: now => new THREE.Vector3(...now[left].pos).add(new THREE.Vector3(...now[right].pos)).multiplyScalar(0.5).setZ(0.002),
  };
}

/** Things in the air: the path of one point, and dust where something hits. All of it follows from
 *  the simulated frames and runs on simulated time, so it slows down and pauses with them. */
export class Particles {
  readonly group = new THREE.Group();
  private batch = new BatchedRenderer();
  private path: ParticleSystem | null = null;
  private dust: ParticleSystem;
  private chips: ParticleSystem;
  private tracer: ReturnType<typeof tracer>;
  private last: THREE.Vector3 | null = null;
  private time = -1;
  private before: Geom[] | null = null;
  private speed = 0; // of the cart
  private rested = new Map<number, number>();
  private pictures = [dot(0.35), dot(1)];
  private place = new THREE.Matrix4();
  private step: number;

  /** `stand` is where the system stands in the lab. */
  constructor(private scene: Scene, geoms: Geom[], private stand: THREE.Vector3) {
    const wide = scene.view.width;
    this.step = PATH_STEP * wide;
    const make = (picture: THREE.Texture, options: Partial<ConstructorParameters<typeof ParticleSystem>[0]>) => {
      const system = new ParticleSystem({
        looping: true, duration: 1, worldSpace: true, emissionOverTime: new ConstantValue(0), renderMode: RenderMode.BillBoard,
        material: new THREE.MeshBasicMaterial({map: picture, transparent: true, depthWrite: false}), ...options,
      });
      this.batch.addSystem(system);
      this.group.add(system.emitter);
      return system;
    };
    this.tracer = tracer(scene, geoms);
    if (this.tracer) {
      const [r, g, b] = this.tracer.color.rgba;
      const color = new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
      this.path = make(this.pictures[0], {
        shape: new PointEmitter(), startLife: new ConstantValue(PATH_LIFE), startSpeed: new ConstantValue(0),
        startSize: new ConstantValue(0.0065 * wide), startColor: new ConstantColor(new Vector4(color.r, color.g, color.b, 1)),
      });
      this.path.addBehavior(fading(0.75));
      this.path.addBehavior(sizing(1, 0.45));
    }
    this.dust = make(this.pictures[1], {
      // It is pushed out from under the part that landed, or the part would hide it.
      shape: new HemisphereEmitter({radius: 0.05 * wide, thickness: 0.5}), startLife: new IntervalValue(0.6, 1.3),
      startSpeed: new IntervalValue(0.3 * wide, 0.9 * wide), startSize: new IntervalValue(0.05 * wide, 0.11 * wide),
      startColor: new ConstantColor(new Vector4(0.2, 0.23, 0.26, 1)),
    });
    this.dust.addBehavior(new LimitSpeedOverLife(new PiecewiseBezier([[new Bezier(0.1 * wide, 0.04 * wide, 0.02 * wide, 0), 0]]), 0.12));
    this.dust.addBehavior(fading(0.42));
    this.dust.addBehavior(sizing(0.5, 1.8));
    this.chips = make(this.pictures[0], {
      shape: new HemisphereEmitter({radius: 0.006 * wide, thickness: 1}), startLife: new IntervalValue(0.25, 0.55),
      startSpeed: new IntervalValue(0.4 * wide, 1.1 * wide), startSize: new IntervalValue(0.003 * wide, 0.006 * wide),
      startColor: new ConstantColor(new Vector4(0.13, 0.17, 0.21, 1)),
    });
    this.chips.addBehavior(new ApplyForce(new Vector3(0, 0, -1), new ConstantValue(9.81)));
    this.chips.addBehavior(fading(1));
    this.group.add(this.batch);
  }

  private put(system: ParticleSystem, count: number, x: number, y: number, z: number) {
    this.place.makeTranslation(x + this.stand.x, y + this.stand.y, z + this.stand.z);
    // `spawn` is private in the types, but it is the one way to place particles without an emitter.
    (system as unknown as {spawn: (n: number, state: unknown, at: THREE.Matrix4) => void})
      .spawn(count, system.emissionState, this.place);
  }

  private follow(geoms: Geom[]) {
    if (!this.path || !this.tracer) return;
    const at = this.tracer.at(geoms);
    if (!this.last || at.distanceTo(this.last) > this.scene.view.width / 2) this.last = at; // moved by a reset
    const way = at.clone().sub(this.last);
    const count = Math.min(60, Math.floor(way.length() / this.step));
    way.setLength(this.step);
    for (let i = 0; i < count; i++) {
      this.last.add(way);
      this.put(this.path, 1, ...this.last.toArray());
    }
  }

  private hits(geoms: Geom[], passed: number) {
    const before = this.before;
    if (!before) return;
    const wide = this.scene.view.width;
    const cart = geoms.findIndex(g => g.name === 'cart');
    if (cart >= 0) {
      const rail = geoms.find(g => g.name === 'rail');
      const speed = (geoms[cart].pos[0] - before[cart].pos[0]) / passed;
      const side = Math.sign(geoms[cart].pos[0]);
      const isAtEnd = rail && Math.abs(geoms[cart].pos[0]) > rail.size[1] - 0.125;
      const hit = side * (this.speed - speed);
      if (isAtEnd && side * this.speed > QUIET && hit > QUIET && this.isRested(cart)) {
        this.put(this.chips, Math.min(26, 6 + 10 * hit), side * (rail.size[1] - 0.01), -0.02, 0.01);
        this.put(this.dust, 5, side * (rail.size[1] - 0.01), 0, 0);
      }
      this.speed = speed;
      return;
    }
    let puffs = 0; // a robot that falls flat lands with many parts at once
    geoms.forEach((geom, i) => {
      if (puffs > 2) return;
      if (geom.shape === 'plane' || geom.rgba[3] === 0) return;
      const isBall = geom.name === 'ball';
      const rolls = this.scene.environment === 'floor' && /ball|tyre|hub|spoke/.test(geom.name);
      const isDrawnOnBall = !geom.name && geom.shape === 'sphere';
      if (rolls || isDrawnOnBall || (this.scene.id === 'ball-and-plate' && !isBall)) return;
      const low = geom.pos[2] - halfHeight(geom);
      const was = before[i].pos[2] - halfHeight(before[i]);
      const falling = (was - low) / passed;
      const near = 0.006 * wide;
      if (low < near && was >= near && falling > QUIET && this.isRested(i)) {
        puffs++;
        this.put(this.dust, Math.min(22, 6 + 7 * falling), geom.pos[0], geom.pos[1], 0.004 * wide);
      }
    });
  }

  private isRested(index: number) {
    if (this.time - (this.rested.get(index) ?? -1) < REST) return false;
    this.rested.set(index, this.time);
    return true;
  }

  clear() {
    this.path?.restart();
    this.dust.restart();
    this.chips.restart();
    this.last = this.before = null;
    this.speed = 0;
    this.rested.clear();
  }

  update(frame: Frame, look: Look) {
    const passed = frame.time - this.time;
    if (passed < 0) this.clear();
    this.time = frame.time;
    if (passed <= 0 || !this.before) {
      // Paused, placed by hand or started again: nothing has moved in simulated time.
      this.before = frame.geoms;
      this.last = this.tracer?.at(frame.geoms) ?? null;
      this.batch.update(0);
      return;
    }
    if (look.path) this.follow(frame.geoms);
    else this.last = null;
    if (look.dust) this.hits(frame.geoms, passed);
    this.before = frame.geoms;
    this.batch.update(passed);
  }

  show(look: Look) {
    if (!look.path) this.path?.restart();
    if (!look.dust) {
      this.dust.restart();
      this.chips.restart();
    }
    this.batch.update(0);
  }

  dispose() {
    this.pictures.forEach(picture => picture.dispose());
  }
}
