import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {type Detail, detailsOf, isLamp, sheet, tyre} from './details';
import type {Geom} from './simulation';
import {finish, type Surfaces} from './surfaces';

function shapeOf({name, shape, size: [a, b, c]}: Geom): THREE.BufferGeometry {
  if (/_tyre$/.test(name)) return tyre(a, b);
  if (/^plate/.test(name)) return sheet(2 * a, 2 * b, 2 * c, 0.08 * Math.min(a, b) + c);
  if (/^wheel_\d/.test(name)) return new THREE.CylinderGeometry(0.86 * a, 0.86 * a, 2 * b, 48).rotateX(Math.PI / 2);
  // MuJoCo gives half sizes, and its capsules and cylinders point along z, not y.
  switch (shape) {
    case 'box': return new RoundedBoxGeometry(2 * a, 2 * b, 2 * c, 2, Math.min(a, b, c, 0.02) * 0.3);
    case 'sphere': return name === 'ball' ? new THREE.SphereGeometry(a, 192, 112) : new THREE.SphereGeometry(a, 40, 24);
    case 'ellipsoid': return new THREE.SphereGeometry(1, 40, 24).scale(a, b, c);
    case 'capsule': return new THREE.CapsuleGeometry(a, 2 * b, 8, 24).rotateX(Math.PI / 2);
    case 'cylinder': return new THREE.CylinderGeometry(a, a, 2 * b, 48).rotateX(Math.PI / 2);
    case 'plane': return new THREE.PlaneGeometry(2 * (a || 5), 2 * (b || 5));
    default: throw new Error(`Cannot draw a ${shape}`);
  }
}

/** Marks that let the eye see a round part turn. They only darken the part's own colour. */
function turningMarks(shape: string) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const c = canvas.getContext('2d')!;
  c.fillStyle = '#fff';
  c.fillRect(0, 0, 256, 256);
  c.fillStyle = c.strokeStyle = '#b4b4b4';
  if (shape === 'sphere') {
    c.fillRect(0, 124, 256, 8);
    for (const x of [0, 64, 128, 192]) c.fillRect(x, 0, 4, 256);
  } else {
    c.lineWidth = 12;
    for (let i = 0; i < 5; i++) {
      const angle = (i * 2 * Math.PI) / 5;
      c.beginPath();
      c.moveTo(128, 128);
      c.lineTo(128 + 90 * Math.cos(angle), 128 + 90 * Math.sin(angle));
      c.stroke();
    }
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

const EYES = '#8fe6ff';

function look(system: string, geom: Geom, surfaces: Surfaces) {
  const {name, shape, rgba: [r, g, b, a]} = geom;
  // The ground of the plain view: quiet, so that the system stands out.
  if (shape === 'plane') return new THREE.MeshStandardMaterial({color: '#dde4e9', roughness: 0.95});
  const brightest = Math.max(r, g, b);
  const isGrey = brightest - Math.min(r, g, b) < 0.08;
  const material = new THREE.MeshStandardMaterial({roughness: 0.42, opacity: a, transparent: a < 1});
  if (/wheel|tyre|roller/.test(name) || (isGrey && brightest < 0.4)) {
    material.setValues({roughness: 0.85, normalMap: surfaces.relief('grain', 2, 2, 1.6)}); // rubber, cast plastic
  } else if (isGrey && brightest < 0.8) {
    material.setValues({roughness: 0.5, metalness: 0.7, roughnessMap: surfaces.picture('brushed', 1, 1), normalMap: surfaces.relief('brushed', 1, 1, 0.6)}); // metal
  } else if (shape === 'capsule' || shape === 'box') {
    material.setValues({roughness: 0.55, roughnessMap: surfaces.picture('grain', 1, 1), normalMap: surfaces.relief('grain', 2, 2, 0.6)}); // powder coat
  }
  material.color.setRGB(r, g, b, THREE.SRGBColorSpace); // painted: the plots use this colour too
  if ((shape === 'sphere' && /^ball/.test(name)) || (shape === 'cylinder' && /wheel/.test(name))) {
    material.map = turningMarks(shape);
  }
  const isBall = shape === 'sphere' && name === 'ball';
  if (isBall) {
    // Pebbled plastic. The pits go inwards, so the highest points are at the true radius.
    const depth = 0.014 * geom.size[0];
    material.setValues({
      displacementMap: surfaces.picture('grain', 4, 2), displacementScale: depth, displacementBias: -depth,
      normalMap: surfaces.relief('grain', 4, 2, 1.6),
    });
  }
  if (isLamp(system, geom)) {
    if (brightest < 0.3) material.emissive.set(EYES);
    else material.emissive.copy(material.color);
    material.emissiveIntensity = 0;
  }
  return finish(material, isBall || isLamp(system, geom) ? 0.6 : 0);
}

/** One moving part, drawn from a MuJoCo geom, with the details that sit on it. */
export class Part {
  readonly mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  readonly isLamp: boolean;
  private details: Detail[] = [];
  private key = '';
  private readonly material: THREE.MeshStandardMaterial;

  constructor(private system: string, geom: Geom, readonly index: number, private surfaces: Surfaces) {
    this.material = look(system, geom, surfaces);
    this.mesh = new THREE.Mesh(new THREE.BufferGeometry(), this.material);
    this.mesh.userData.part = this;
    this.mesh.castShadow = geom.shape !== 'plane' && geom.rgba[3] === 1;
    this.mesh.receiveShadow = true;
    this.isLamp = isLamp(system, geom);
  }

  get meshes(): THREE.Mesh[] {
    return [this.mesh, ...this.details.map(d => d.mesh)];
  }

  /** Follow the simulation. Says whether the part got a new shape. */
  update(geom: Geom) {
    const key = geom.shape + geom.size;
    const isNew = key !== this.key;
    if (isNew) {
      this.key = key;
      this.mesh.geometry.dispose();
      this.mesh.geometry = shapeOf(geom);
      for (const {mesh} of this.details) {
        mesh.geometry.dispose();
        this.mesh.remove(mesh);
      }
      this.details = detailsOf(this.system, geom, this.surfaces);
      if (this.details.length) this.mesh.add(...this.details.map(d => d.mesh));
    }
    this.mesh.position.set(...geom.pos);
    const [w, x, y, z] = geom.quat;
    this.mesh.quaternion.set(x, y, z, w);
    return isNew;
  }

  /** Lift the details off the part, from 0 (in place) to 1. */
  open(amount: number) {
    for (const {mesh, lift} of this.details) mesh.position.copy(lift).multiplyScalar(amount);
  }

  shine(amount: number) {
    this.material.emissiveIntensity = 4 * amount;
  }

  highlight(isOn: boolean) {
    if (this.isLamp) return;
    const {emissive, color} = this.mesh.material;
    if (isOn) emissive.copy(color).lerp(new THREE.Color('white'), 0.15).multiplyScalar(0.18);
    else emissive.set(0);
  }
}
