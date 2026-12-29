import * as THREE from 'three';

const INK = '#17324d';
const CREASE = 32; // degrees between two faces that earn a line
const LINE = 1.5; // px, the outer line; creases are the thinnest line there is
const FINE = 0.5; // px, the same line where everything is small

/** Draws the world as an ink drawing: flat steps of each part's own colour, creases, and an outer line. */
export class Ink {
  private pen = new THREE.LineBasicMaterial({color: INK, transparent: true, opacity: 0.7});
  private steps: THREE.DataTexture;
  private hull: THREE.MeshBasicMaterial;
  private line = {value: LINE};
  private size = {value: new THREE.Vector2(1, 1)};
  private kept = new Map<THREE.Mesh, THREE.Material>();
  private toons = new Map<THREE.Material, THREE.MeshToonMaterial>();
  private lines = new Map<THREE.Mesh, THREE.Object3D[]>();

  constructor() {
    this.steps = new THREE.DataTexture(new Uint8Array([150, 214, 255]), 3, 1, THREE.RedFormat);
    this.steps.needsUpdate = true;
    // The outer line: the same shape again, a little fatter and inside out.
    this.hull = new THREE.MeshBasicMaterial({color: INK, side: THREE.BackSide});
    this.hull.onBeforeCompile = shader => {
      shader.uniforms.inkSize = this.size;
      shader.uniforms.inkLine = this.line;
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nuniform vec2 inkSize;\nuniform float inkLine;')
        .replace('#include <project_vertex>', `#include <project_vertex>
          vec2 out2 = (projectionMatrix * modelViewMatrix * vec4(normal, 0.0)).xy;
          float far2 = length(out2);
          if (far2 > 0.0) gl_Position.xy += out2 / far2 * 2.0 * inkLine / inkSize * gl_Position.w;`);
    };
  }

  /** Thinner lines, for a view from far away. */
  setFine(isFine: boolean) {
    this.line.value = isFine ? FINE : LINE;
    this.pen.opacity = isFine ? 0.35 : 0.7;
  }

  resize(width: number, height: number) {
    this.size.value.set(width, height);
  }

  /** Draw this mesh in ink. Also call it again when its shape changed. */
  draw(mesh: THREE.Mesh, hasLines = true) {
    this.drop(mesh);
    const real = mesh.material as THREE.MeshStandardMaterial;
    let toon = this.toons.get(real);
    if (!toon) {
      toon = new THREE.MeshToonMaterial({
        color: real.color.clone().lerp(new THREE.Color('#ffffff'), 0.18), map: real.map, gradientMap: this.steps,
        transparent: real.transparent, opacity: real.opacity,
      });
      this.toons.set(real, toon);
    }
    this.kept.set(mesh, real);
    mesh.material = toon;
    if (!hasLines) return;
    if (mesh instanceof THREE.InstancedMesh) {
      const outer = new THREE.InstancedMesh(mesh.geometry, this.hull, mesh.count);
      outer.instanceMatrix = mesh.instanceMatrix;
      mesh.add(outer);
      this.lines.set(mesh, [outer]);
      return;
    }
    const crease = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, CREASE), this.pen);
    const outer = new THREE.Mesh(mesh.geometry, this.hull);
    mesh.add(crease, outer);
    this.lines.set(mesh, [crease, outer]);
  }

  private drop(mesh: THREE.Mesh) {
    const real = this.kept.get(mesh);
    if (!real) return;
    mesh.material = real;
    this.kept.delete(mesh);
    const lines = this.lines.get(mesh);
    if (!lines) return;
    mesh.remove(...lines);
    if (lines[0] instanceof THREE.LineSegments) lines[0].geometry.dispose();
    this.lines.delete(mesh);
  }

  clear() {
    for (const mesh of [...this.kept.keys()]) this.drop(mesh);
  }

  dispose() {
    this.clear();
    this.toons.forEach(toon => toon.dispose());
    this.steps.dispose();
    this.pen.dispose();
    this.hull.dispose();
  }
}
