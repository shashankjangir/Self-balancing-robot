import {Effect, EffectAttribute} from 'postprocessing';
import * as THREE from 'three';

const MOTES = 1500;

/** Value noise in three dimensions, and the light of a row of windows, for the shaders below.
 *  `beam` says how much window light passes through a point, before anything stands in its way. */
const LIGHT = /* glsl */ `
  uniform mat3 toLight; // turns the world so that the light falls along -z
  uniform float wide;   // m, the width of the view, which sets the size of the windows

  float hash3(vec3 p) {
    p = fract(p * 0.3183099 + 0.1);
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }
  float noise3(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
      mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y),
      f.z);
  }
  float beam(vec3 p) {
    vec2 at = (toLight * p).xy / wide;
    float pane = fract(at.x / 0.42);
    float edges = smoothstep(0.0, 0.08, pane) * smoothstep(0.5, 0.42, pane);
    return edges * smoothstep(1.5, 1.0, abs(at.y));
  }
`;

type Air = {toLight: THREE.Matrix3; wide: number};

/** Window light made visible by the air. For every pixel it walks along the line of sight and adds up
 *  the light that the air sends to the eye. It asks the lamp's shadow map at each step, so the
 *  machine cuts dark shafts out of the bright ones. */
export class Shafts extends Effect {
  constructor(private camera: THREE.PerspectiveCamera, private lamp: THREE.DirectionalLight, air: Air) {
    super('Shafts', /* glsl */ `
      uniform highp sampler2DShadow shade;
      uniform mat4 toShade;
      uniform mat4 fromScreen;
      uniform vec3 eye;
      uniform float middle; // m from the eye to the system
      uniform float amount;
      uniform float clock;
      uniform float floorAt;
      uniform int steps;
      ${LIGHT}
      void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
        outputColor = inputColor;
        if (amount <= 0.0) return;
        vec4 hit = fromScreen * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
        vec3 way = hit.xyz / hit.w - eye;
        float far = length(way);
        way /= far;
        // Only the air around and behind the system: haze in front would dull the colours of its parts,
        // and those are the colours of the plots.
        float from = max(0.0, middle - 0.12 * wide);
        float to = min(far, middle + 2.2 * wide);
        float stride = max(0.0, to - from) / float(steps);
        // Every pixel starts a little further on, which turns bands into fine grain.
        float at = from + stride * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
        float light = 0.0;
        for (int i = 0; i < steps && stride > 0.0; i++) {
          vec3 p = eye + way * at;
          at += stride;
          float here = beam(p);
          if (here > 0.001) {
            vec3 s = (toShade * vec4(p, 1.0)).xyz;
            bool isInside = all(greaterThan(s, vec3(0.0))) && all(lessThan(s, vec3(1.0)));
            float lit = isInside ? texture(shade, vec3(s.xy, s.z - 0.002)) : 1.0;
            float low = 1.0 + 0.6 * exp(-max(0.0, p.z - floorAt) * 3.0 / wide); // the air is thicker near the floor
            light += here * lit * low;
          }
        }
        // The dust is uneven. Once for each pixel is enough, and far cheaper than at every step.
        vec3 cloud = eye + way * min(to, middle + 0.4 * wide);
        light *= 0.5 + noise3(cloud * 5.0 / wide + vec3(0.0, 0.0, -0.12 * clock));
        light = 1.0 - exp(-light * stride / wide * 0.55);
        // The room is a little darker, or bright shafts would not show on bright walls.
        outputColor.rgb = inputColor.rgb * (1.0 - 0.1 * amount) + vec3(1.0, 0.93, 0.79) * light * 0.3 * amount;
      }
    `, {
      attributes: EffectAttribute.DEPTH,
      uniforms: new Map<string, THREE.Uniform>([
        ['shade', new THREE.Uniform(null)], ['toShade', new THREE.Uniform(lamp.shadow.matrix)],
        ['fromScreen', new THREE.Uniform(new THREE.Matrix4())], ['eye', new THREE.Uniform(new THREE.Vector3())],
        ['middle', new THREE.Uniform(1)], ['amount', new THREE.Uniform(0)], ['clock', new THREE.Uniform(0)],
        ['floorAt', new THREE.Uniform(0)], ['steps', new THREE.Uniform(14)],
        ['toLight', new THREE.Uniform(air.toLight)], ['wide', new THREE.Uniform(air.wide)],
      ]),
    });
  }

  set(name: 'amount' | 'wide' | 'middle' | 'clock' | 'floorAt' | 'steps', value: number) {
    this.uniforms.get(name)!.value = value;
  }

  override update() {
    this.uniforms.get('shade')!.value = this.lamp.shadow.map?.depthTexture ?? null;
    this.uniforms.get('fromScreen')!.value.multiplyMatrices(this.camera.matrixWorld, this.camera.projectionMatrixInverse);
    this.uniforms.get('eye')!.value.setFromMatrixPosition(this.camera.matrixWorld);
  }
}

/** Dust that drifts through the window light. The graphics card works out where every grain is from
 *  the simulated time alone, so it stands still while the simulation is paused. */
export class Motes {
  readonly points: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial>;

  constructor(air: Air) {
    const geometry = new THREE.BufferGeometry();
    const places = Float32Array.from({length: 3 * MOTES}, () => Math.random());
    geometry.setAttribute('position', new THREE.BufferAttribute(places, 3));
    this.points = new THREE.Points(geometry, new THREE.ShaderMaterial({
      uniforms: {
        toLight: {value: air.toLight}, wide: {value: air.wide}, clock: {value: 0}, middle: {value: new THREE.Vector3()},
        tall: {value: 1},
      },
      vertexShader: /* glsl */ `
        uniform float clock;
        uniform vec3 middle;
        uniform float tall; // px
        varying float bright;
        ${LIGHT}
        void main() {
          float own = hash3(position * 91.7);
          vec3 drift = vec3(0.012, 0.008, -0.006 - 0.01 * own) * clock;
          vec3 sway = 0.02 * vec3(sin(clock * 0.7 + own * 40.0), cos(clock * 0.5 + own * 70.0), sin(clock * 0.4 + own * 20.0));
          vec3 size = vec3(1.8, 1.8, 1.0) * wide;
          // The cloud goes along with the camera, but each grain keeps its place in the room.
          vec3 p = middle + (fract(position + drift + sway - middle / size) - 0.5) * size;
          bright = beam(p) * (0.35 + 0.65 * own);
          vec4 seen = viewMatrix * vec4(p, 1.0);
          gl_Position = projectionMatrix * seen;
          gl_PointSize = clamp(0.0016 * wide * (0.5 + own) * projectionMatrix[1][1] * tall / -seen.z, 1.0, 5.0);
        }`,
      fragmentShader: /* glsl */ `
        varying float bright;
        void main() {
          float soft = smoothstep(0.5, 0.1, length(gl_PointCoord - 0.5));
          gl_FragColor = vec4(1.0, 0.95, 0.86, soft * bright * 0.8);
        }`,
      transparent: true, depthWrite: false,
    }));
    this.points.frustumCulled = false;
  }

  update(clock: number, middle: THREE.Vector3, tall: number, wide: number) {
    const {uniforms} = this.points.material;
    uniforms.wide.value = wide;
    uniforms.clock.value = clock;
    uniforms.middle.value.copy(middle);
    uniforms.tall.value = tall;
  }
}
