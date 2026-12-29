import * as THREE from 'three';

/** A polished floor or bench top. The world is drawn a second time as seen in a mirror at that height,
 *  and laid over the surface: blurred, uneven, and stronger at a flat angle, as polish is. */
export class Reflection {
  readonly mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private target = new THREE.WebGLRenderTarget(8, 8, {
    type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter,
  });
  private eye = new THREE.PerspectiveCamera();
  private mirror = new THREE.Matrix4();
  private flip = new THREE.Matrix4().makeScale(-1, 1, 1); // so that front faces stay front faces
  private toPicture = new THREE.Matrix4();
  private plane = new THREE.Plane();
  private share = 0.4; // of the resolution of the view

  constructor(w: number, d: number, x: number, y: number, z: number, strength: number, isEndless: boolean) {
    this.eye.matrixAutoUpdate = this.eye.matrixWorldAutoUpdate = false;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.ShaderMaterial({
      uniforms: {
        picture: {value: this.target.texture}, toPicture: {value: this.toPicture}, strength: {value: strength},
        reach: {value: isEndless ? w / 2 : 0},
      },
      vertexShader: /* glsl */ `
        uniform mat4 toPicture;
        varying vec4 spot;
        varying vec3 place;
        varying vec2 local;
        void main() {
          vec4 p = modelMatrix * vec4(position, 1.0);
          place = p.xyz;
          local = position.xy;
          spot = toPicture * p;
          gl_Position = projectionMatrix * viewMatrix * p;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D picture;
        uniform float strength;
        uniform float reach;
        varying vec4 spot;
        varying vec3 place;
        varying vec2 local;
        float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float noise2(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), f.x), f.y);
        }
        void main() {
          float wear = 0.6 * noise2(place.xy * 7.0) + 0.4 * noise2(place.xy * 31.0); // where polish wore off
          vec3 color = textureLod(picture, spot.xy / spot.w, 0.8 + 2.2 * wear).rgb;
          float flatness = pow(1.0 - abs(normalize(cameraPosition - place).z), 3.0);
          float fade = reach > 0.0 ? smoothstep(reach, 0.4 * reach, length(local)) : 1.0;
          gl_FragColor = vec4(color, strength * (0.3 + 0.7 * flatness) * (1.15 - 0.5 * wear) * fade);
        }`,
      transparent: true, depthWrite: false,
    }));
    this.mesh.position.set(x, y, z + 0.0006);
    this.mesh.name = 'reflection';
  }

  resize(width: number, height: number) {
    this.target.setSize(Math.ceil(width * this.share), Math.ceil(height * this.share));
  }

  /** For slow computers. */
  simplify(width: number, height: number) {
    this.share = 0.2;
    this.resize(width, height);
  }

  /** Draw the mirrored world. `hidden` are things that a mirror should not show. */
  draw(renderer: THREE.WebGLRenderer, world: THREE.Scene, camera: THREE.PerspectiveCamera, hidden: THREE.Object3D[]) {
    camera.updateMatrixWorld();
    const {eye} = this;
    const {z} = this.mesh.getWorldPosition(new THREE.Vector3());
    this.mirror.makeTranslation(0, 0, 2 * z).scale(new THREE.Vector3(1, 1, -1));
    eye.matrixWorld.multiplyMatrices(this.mirror, camera.matrixWorld).multiply(this.flip);
    eye.matrixWorldInverse.copy(eye.matrixWorld).invert();
    eye.near = camera.near;
    eye.far = camera.far;
    eye.projectionMatrix.copy(camera.projectionMatrix);
    eye.projectionMatrix.elements[8] *= -1; // a sideways offset is mirrored too
    this.toPicture.makeTranslation(0.5, 0.5, 0.5).scale(new THREE.Vector3(0.5, 0.5, 0.5))
      .multiply(eye.projectionMatrix).multiply(eye.matrixWorldInverse);

    // Cut off everything below the surface with a slanted near plane (Lengyel's method).
    this.plane.set(new THREE.Vector3(0, 0, 1), -z).applyMatrix4(eye.matrixWorldInverse);
    const cut = new THREE.Vector4(...this.plane.normal.toArray(), this.plane.constant);
    const e = eye.projectionMatrix.elements;
    const corner = new THREE.Vector4(
      (Math.sign(cut.x) + e[8]) / e[0], (Math.sign(cut.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14],
    );
    cut.multiplyScalar(2 / cut.dot(corner));
    e[2] = cut.x;
    e[6] = cut.y;
    e[10] = cut.z + 1;
    e[14] = cut.w;
    eye.projectionMatrixInverse.copy(eye.projectionMatrix).invert();

    const shown = [this.mesh, ...hidden].filter(thing => thing.visible);
    shown.forEach(thing => (thing.visible = false));
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(world, eye);
    renderer.setRenderTarget(null);
    shown.forEach(thing => (thing.visible = true));
  }

  dispose() {
    this.target.dispose();
  }
}
