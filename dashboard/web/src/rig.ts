import gsap from 'gsap';
import * as THREE from 'three';
import type {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import type {Vector} from './simulation';

const FOLLOW = 0.15; // s that the camera takes to catch up
export const calm = matchMedia('(prefers-reduced-motion: reduce)');

/** Seconds, or nothing for people who asked for less motion. */
export const pace = (seconds: number) => (calm.matches ? 0 : seconds);

export type Framing = {
  directions: Record<string, Vector>; // where the camera stands, seen from what it looks at
  span: number; lowest: number; // rad; keeps the camera above the floor or the bench
  height: () => number; // m that must fit
  wanted: () => THREE.Vector3; // what the camera looks at
};

/** Holds the camera. It frames the system by itself, until the user turns the view by hand;
 *  after that it only keeps up with the system. */
export class Rig {
  private pose = {heading: 0, height: 0, far: 1, hop: 0, shift: new THREE.Vector3()}; // `far` 1 just fits
  private focus = new THREE.Vector3();
  private homing: object | null = null;
  private isFree = false; // turned by hand
  private inset = 0;
  private wide = 1;
  private tall = 1;
  private moving: gsap.core.Tween | null = null;

  constructor(
    private camera: THREE.PerspectiveCamera, private orbit: OrbitControls, public framing: Framing,
    private invalidate: () => void,
  ) {
    this.focus.copy(framing.wanted());
    this.setLimits();
    this.aimAt('Reset');
    orbit.addEventListener('start', () => {
      this.moving?.kill();
      this.isFree = true;
    });
  }

  get isMoving() {
    return Boolean(this.moving?.isActive());
  }

  private angles(name: string) {
    const way = new THREE.Vector3(...this.framing.directions[name]).normalize();
    return {
      heading: Math.atan2(way.y, way.x),
      height: Math.min(Math.asin(way.z), Math.PI / 2 - 0.001),
    };
  }

  private aimAt(name: string) {
    Object.assign(this.pose, this.angles(name), {far: 1, hop: 0});
    this.pose.shift.set(0, 0, 0);
  }

  /** How far away the system just fits below the buttons. */
  private get distance() {
    const half = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const height = (this.framing.height() * this.tall) / (this.tall - this.inset);
    return (Math.max(height, (this.framing.span * this.tall) / this.wide) / 2 / half) * 1.04;
  }

  resize(wide: number, tall: number, inset: number) {
    Object.assign(this, {wide, tall, inset});
    this.camera.aspect = wide / tall;
    // Moves the picture down, so that its middle is the middle of the space below the buttons.
    this.camera.setViewOffset(wide, tall, 0, -inset / 2, wide, tall);
  }

  /** Read the pose back from a camera that was turned by hand. */
  private take() {
    if (!this.isFree) return;
    const away = this.camera.position.clone().sub(this.orbit.target);
    const distance = away.length();
    Object.assign(this.pose, {
      heading: Math.atan2(away.y, away.x), height: Math.asin(away.z / distance), far: distance / this.distance, hop: 0,
    });
    this.pose.shift.copy(this.orbit.target).sub(this.focus);
    this.isFree = false;
  }

  private go(to: {heading?: number; height?: number; far?: number}, seconds: number, ease: string, isHome = false, hop = 0) {
    this.moving?.kill();
    const from = this.pose.shift.clone();
    const progress = {shift: 1};
    if (isHome) this.homing = progress;
    if (isHome) gsap.to(progress, {shift: 0, duration: seconds, ease, onUpdate: () => {
      if (this.isFree || this.homing !== progress) return; // overtaken by a newer move
      this.pose.shift.copy(from).multiplyScalar(progress.shift);
      this.pose.hop = hop * Math.sin(Math.PI * progress.shift);
    }});
    this.moving = gsap.to(this.pose, {...to, duration: seconds, ease, onUpdate: this.invalidate, onComplete: this.invalidate});
  }

  look(name: string, seconds?: number, hop = 0) {
    this.take();
    const {heading, height} = this.angles(name);
    // The short way round; a longer way takes a little longer.
    const turn = Math.atan2(Math.sin(heading - this.pose.heading), Math.cos(heading - this.pose.heading));
    const size = Math.min(1, Math.hypot(turn, height - this.pose.height) / Math.PI);
    this.go({heading: this.pose.heading + turn, height, far: 1}, pace(seconds ?? 0.4 + 0.45 * size), 'power3.inOut', true, hop);
  }

  zoom(factor: number) {
    this.take();
    const {distance} = this;
    const {minDistance, maxDistance} = this.orbit;
    const far = THREE.MathUtils.clamp(this.pose.far * factor, minDistance / distance, maxDistance / distance);
    this.go({far}, pace(0.22), 'power3.out');
  }

  turn(sideways: number, upwards: number) {
    this.take();
    const height = THREE.MathUtils.clamp(this.pose.height + upwards, this.framing.lowest, 1.55);
    this.go({heading: this.pose.heading + sideways, height}, pace(0.18), 'power2.out');
  }

  /** Fly to another system: back off, rise a little, and come down in front of it. */
  travel(framing: Framing, name = 'Reset', isInstant = false) {
    this.take();
    const away = this.camera.position.clone().sub(this.orbit.target);
    const target = this.orbit.target.clone();
    this.framing = framing;
    this.setLimits();
    this.focus.copy(framing.wanted());
    // The same place as before, now told from the new system.
    this.pose.far = away.length() / this.distance;
    this.pose.hop = 0;
    this.pose.shift.copy(target).sub(this.focus);
    if (isInstant) return this.aimAt(name);
    const far = this.pose.shift.length();
    this.look(name, 0.75 + 0.35 * Math.sqrt(far), 0.16 * far);
  }

  private setLimits() {
    const {span, lowest} = this.framing;
    this.orbit.minDistance = 0.3 * span;
    this.orbit.maxDistance = Math.max(12, 5 * span);
    this.orbit.maxPolarAngle = Math.PI / 2 - lowest;
  }

  /** Move the camera. Says whether it still has some way to go. */
  update(elapsed: number, mayFollow: boolean) {
    let isBehind = false;
    if (mayFollow) {
      const way = this.framing.wanted().sub(this.focus);
      isBehind = way.length() >= 0.0005;
      if (isBehind && !calm.matches && way.length() < this.framing.span) way.multiplyScalar(1 - Math.exp(-elapsed / FOLLOW));
      this.focus.add(way);
      if (this.isFree) {
        this.camera.position.add(way);
        this.orbit.target.add(way);
      }
    }
    if (!this.isFree) {
      const {heading, far, hop, shift} = this.pose;
      const height = Math.min(Math.PI / 2 - 0.001, this.pose.height + 0.05 * hop);
      this.orbit.target.copy(this.focus).add(shift);
      this.camera.position.set(
        Math.cos(height) * Math.cos(heading), Math.cos(height) * Math.sin(heading), Math.sin(height),
      ).multiplyScalar(far * this.distance + hop).add(this.orbit.target);
      // Not through the orbit controls: their limits are for turning by hand.
      this.camera.lookAt(this.orbit.target);
    }
    return isBehind;
  }

  dispose() {
    this.moving?.kill();
  }
}
