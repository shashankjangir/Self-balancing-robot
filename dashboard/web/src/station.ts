import * as THREE from 'three';
import {Part} from './parts';
import {Particles} from './particles';
import type {Look} from './look';
import type {Reflection} from './reflection';
import type {Framing} from './rig';
import {buildStand} from './scenery';
import {driveColour, type Frame, type Geom, movesInOnePlane, type Scene} from './simulation';
import type {Surfaces} from './surfaces';

/** Where each system stands in the lab, in metres. Benches stand along the back wall and have their
 *  systems' zero at working height; the robots have the floor in front of them to themselves.
 *  Floor robots stand on whole metres, so that the marks on the floor are right for them. */
const STANDS: Record<string, [number, number, number]> = {
  'cart-pendulum': [-6.6, 0, 1.35],
  'double-pendulum': [-1.3, 0, 1.35],
  'ball-and-plate': [3, 0.5, 0.9],
  'two-wheel-robot': [3, -4, 0],
  ballbot: [7, -2, 0],
  sily: [-1, -4, 0],
};
const SPARE: [number, number, number] = [-3, -5, 0]; // for a system that has no place yet

/** How far each system comes apart, as a share of the distance to its middle. */
const SPREAD: Record<string, number> = {'two-wheel-robot': 1.1, ballbot: 0.75, sily: 0.9, 'ball-and-plate': 0.9};
const SPREAD_ON_RAIL = 0.45;
const FIXED = /^(rail|stop_|centre_mark)/; // the cart's rail stays where it is

const UP = new THREE.Vector3(0, 0, 1);
const Y = new THREE.Vector3(0, 1, 0);

/** A pointing marker drawn over everything else: arrows and the taut line of a pull. */
class Marker {
  readonly group = new THREE.Group();
  private shaft: THREE.Mesh;
  private tip: THREE.Mesh;

  constructor(color: string, radius: number, tip: THREE.BufferGeometry) {
    const paint = new THREE.MeshBasicMaterial({color, depthTest: false, transparent: true, toneMapped: false});
    this.shaft = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, 1, 16).translate(0, 0.5, 0), paint);
    this.tip = new THREE.Mesh(tip, paint);
    this.group.add(this.shaft, this.tip);
    this.shaft.renderOrder = this.tip.renderOrder = 1;
    this.group.visible = false;
  }

  point(from: THREE.Vector3, along: THREE.Vector3, length: number) {
    this.group.position.copy(from);
    this.group.quaternion.setFromUnitVectors(Y, along);
    this.shaft.scale.y = Math.max(length, 0.001);
    this.tip.position.y = length;
  }
}

/** One system in the lab: its parts, its furniture and its arrows, all in the system's own coordinates. */
export class Station {
  readonly group = new THREE.Group();
  readonly stand: THREE.Group;
  readonly parts: Part[];
  readonly particles: Particles;
  readonly reflection: Reflection | null;
  readonly isFlat: boolean;
  readonly framing: Framing;
  /** What a click in the view of the whole lab may hit. */
  readonly zone: THREE.Box3;
  /** From 0 (together) to 1 (taken apart). Only the drawing comes apart. */
  readonly apart = {amount: 0};
  readonly lamps = {amount: 0};
  readonly markers: THREE.Object3D[];
  private course?: THREE.Group;
  private showCourse() {
    const nav = this.frame.navigation;
    if (!nav) {
      if (this.course) this.course.visible = false;
      return;
    }
    if (!this.course) {
      this.course = new THREE.Group();
      this.group.add(this.course);
      const target = new THREE.Mesh(new THREE.RingGeometry(.066, .1, 40),
        new THREE.MeshBasicMaterial({color: 0x00b997, side: THREE.DoubleSide}));
      this.course.add(target);
      const post = new THREE.CylinderGeometry(nav.radius, nav.radius, .32, 24).rotateX(Math.PI / 2);
      const orange = new THREE.MeshStandardMaterial({color: 0xe56828});
      for (let i = 0; i < 12; i++) this.course.add(new THREE.Mesh(post, i === 0 ? orange : orange.clone()));
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(120 * 6), 3));
      const rays = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({color: 0x00aaad, transparent: true, opacity: .4}));
      rays.frustumCulled = false;
      this.course.add(rays);
    }
    this.course.visible = true;
    const children = this.course.children;
    children[0].position.set(...nav.goal, .006);
    for (let i = 0; i < 12; i++) {
      children[i + 1].visible = i < nav.posts.length;
      if (nav.posts[i]) {
        const post = children[i + 1] as THREE.Mesh<THREE.CylinderGeometry, THREE.MeshStandardMaterial>;
        post.position.set(...nav.posts[i], .16);
        post.material.color.setHex(nav.triggered && i === nav.posts.length - 1 ? 0x913dcc : 0xe56828);
      }
    }
    const rays = children[13] as THREE.LineSegments;
    const height = this.scene.id === 'ballbot' ? .25 : .12;
    const positions = rays.geometry.attributes.position;
    nav.points.forEach(([x, y], i) => {
      positions.setXYZ(2 * i, ...nav.origin, height);
      positions.setXYZ(2 * i + 1, x, y, height);
    });
    positions.needsUpdate = true;
    rays.geometry.setDrawRange(0, nav.points.length * 2);
  }

  private arrows: Marker[];
  private pull: Marker;
  private middle = new THREE.Vector3();
  private top = 0; // m, how high the parts reach while apart
  private spread: number;

  constructor(
    readonly scene: Scene, public frame: Frame, surfaces: Surfaces, token: (name: string) => string,
    private onShape: (part: Part) => void,
  ) {
    const {width: span, height, centre} = scene.view;
    const scale = span / 2.4;
    this.isFlat = movesInOnePlane(scene);
    this.spread = SPREAD[scene.id] ?? SPREAD_ON_RAIL;
    this.group.position.set(...(STANDS[scene.id] ?? SPARE));
    this.parts = frame.geoms.map((geom, i) => new Part(scene.id, geom, i, surfaces));
    this.stand = buildStand(scene, frame, surfaces);
    this.reflection = this.stand.getObjectByName('reflection')?.userData.reflection ?? null;
    this.particles = new Particles(scene, frame.geoms, this.group.position);
    this.arrows = scene.drives.map((_, i) => {
      const head = new THREE.ConeGeometry(0.032 * scale, 0.07 * scale, 24).translate(0, 0.035 * scale, 0);
      return new Marker(token(driveColour(i)), 0.011 * scale, head);
    });
    this.pull = new Marker(token('--color-accent'), 0.004 * scale, new THREE.SphereGeometry(0.016 * scale, 20, 12));
    this.markers = [this.pull.group, ...this.arrows.map(a => a.group)];
    this.group.add(this.stand, ...this.parts.map(p => p.mesh), ...this.markers);

    const isFloor = scene.environment === 'floor';
    const around = Math.max(0.6, 0.5 * span);
    this.zone = new THREE.Box3(
      new THREE.Vector3(-around, -0.6, isFloor ? 0 : -this.group.position.z), new THREE.Vector3(around, 0.6, isFloor ? height : Math.max(0.7, height / 2)),
    ).translate(this.group.position);
    this.framing = {
      span, lowest: this.isFlat ? -0.15 : 0.02,
      directions: {
        Front: [0, -1, 0.12], Side: [1, 0, 0.12], Top: [0, -0.001, 1],
        Reset: this.isFlat ? [0, -1, 0.2] : isFloor ? [0.4, -1, 0.3] : [0.3, -1, 0.55],
      },
      // On a rail there is room for the parts already.
      height: () => this.frame.navigation ? Math.max(this.frame.height, 0.88) : (this.isFlat ? this.frame.height
        : THREE.MathUtils.lerp(this.frame.height, Math.max(this.frame.height, 1.35 * this.top), this.apart.amount)),
      wanted: () => {
        const wanted = new THREE.Vector3(...(scene.follow ? this.frame.centre : centre));
        if (!this.isFlat) wanted.z = THREE.MathUtils.lerp(wanted.z, Math.max(wanted.z, this.top / 2), this.apart.amount);
        return wanted.add(this.group.position);
      },
    };
    this.place();
  }

  /** How far shadows have to reach. */
  get reach() {
    const {width, height} = this.scene.view;
    return this.isFlat ? width * 0.75 : Math.max(width, height) * 1.1;
  }

  /** The point that the parts move away from: what the system stands on, or its cart. */
  private findMiddle() {
    const named = (name: string) => this.frame.geoms.find(g => g.name === name)?.pos;
    const cart = named('cart');
    if (cart) this.middle.set(...cart);
    else this.middle.set(...this.frame.centre).setZ((named('base') ?? named('left_tyre') ?? named('ball') ?? [0, 0, 0])[2]);
  }

  /** What a part moves with: small dots without a name sit on the ball or the head. */
  private carrier(i: number) {
    const {geoms} = this.frame;
    if (geoms[i].name || geoms[i].shape !== 'sphere') return i;
    const far = (j: number) => Math.hypot(...geoms[j].pos.map((at, k) => at - geoms[i].pos[k]));
    const [near] = geoms.flatMap((g, j) => (/^(ball|head)$/.test(g.name) ? [j] : [])).sort((a, b) => far(a) - far(b));
    return near ?? i;
  }

  /** Put every part where the last frame has it. */
  place() {
    const {geoms} = this.frame;
    const {amount} = this.apart;
    const along = new THREE.Vector3();
    if (amount) this.findMiddle();
    this.top = 0;
    this.parts.forEach((part, i) => {
      if (part.update(geoms[i])) this.onShape(part);
      part.open(amount);
      if (!amount || geoms[i].shape === 'plane' || FIXED.test(geoms[i].name)) return;
      along.set(...(geoms[this.carrier(i)] as Geom).pos).sub(this.middle);
      part.mesh.position.addScaledVector(along, this.spread * amount);
      this.top = Math.max(this.top, geoms[i].pos[2] + this.spread * along.z);
    });
  }

  /** Show the last frame: parts, arrows, and what is in the air. */
  show(look: Look) {
    const {frame, scene} = this;
    const {width: span} = scene.view;
    const from = new THREE.Vector3();
    const along = new THREE.Vector3();
    this.place();
    this.showCourse();
    this.particles.update(frame, look);
    scene.drives.forEach((drive, i) => {
      const value = frame.drives[drive.id] ?? 0;
      const anchor = frame.anchors[drive.id];
      const length = (Math.abs(value) / drive.max) * span * 0.25;
      this.arrows[i].group.visible = length > span * 0.001 && !this.apart.amount;
      if (!anchor) return;
      along.set(...anchor.axis).normalize().multiplyScalar(Math.sign(value) || 1);
      this.arrows[i].point(from.set(...anchor.pos), along, length);
    });
    // While paused a held part goes straight to the pointer, so there is no pull to show.
    this.pull.group.visible = Boolean(frame.grab && frame.running);
    if (frame.grab) {
      from.set(...frame.grab.from);
      along.set(...frame.grab.to).sub(from);
      const length = along.length();
      this.pull.point(from, length > 1e-6 ? along.divideScalar(length) : along.copy(UP), length);
    }
  }

  /** Nobody controls it any more: no arrows, no lit lamps. It stays as it was left. */
  rest() {
    this.markers.forEach(marker => (marker.visible = false));
    if (this.course) this.course.visible = false;
    this.shine(0);
  }

  shine(amount: number) {
    this.lamps.amount = amount;
    this.parts.forEach(part => part.isLamp && part.shine(amount));
  }
}
