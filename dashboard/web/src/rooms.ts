import * as THREE from 'three';

/** A window with rooms behind it that do not exist. For every pixel the shader follows the line of sight
 *  into a box and works out which wall, ceiling or desk it meets (interior mapping). */
export function windowOnRooms(w: number, h: number, across: number, up: number, depth: number) {
  const material = new THREE.ShaderMaterial({
    uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
      count: {value: new THREE.Vector2(across, up)}, size: {value: new THREE.Vector3(w / across, h / up, depth)},
    }]),
    vertexShader: /* glsl */ `
      #include <fog_pars_vertex>
      varying vec2 at;
      varying vec3 way;
      void main() {
        at = uv;
        way = position - (inverse(modelMatrix) * vec4(cameraPosition, 1.0)).xyz;
        #include <begin_vertex>
        #include <project_vertex>
        #include <fog_vertex>
      }`,
    fragmentShader: /* glsl */ `
      #include <fog_pars_fragment>
      uniform vec2 count;
      uniform vec3 size;
      varying vec2 at;
      varying vec3 way;
      float hash2(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
      void main() {
        vec2 room = floor(at * count);
        vec3 start = vec3(fract(at * count), 0.0); // every room is a box of 1 by 1 by 1
        vec3 ray = way / size;
        ray += vec3(equal(ray, vec3(0.0))) * 1e-5;
        vec3 far = (vec3(step(0.0, ray.xy), -1.0) - start) / ray;
        float hit = min(min(far.x, far.y), far.z);
        vec3 p = start + ray * hit;
        float chance = hash2(room);
        float lit = chance > 0.35 ? 1.0 : 0.45;

        vec3 color = mix(vec3(0.60, 0.65, 0.69), vec3(0.68, 0.66, 0.61), hash2(room + 7.0)); // back wall
        if (hit == far.x) color *= 0.82;
        else if (hit == far.y) {
          color = ray.y > 0.0 ? vec3(0.74) : vec3(0.36, 0.38, 0.40);
          // A light in the ceiling
          if (ray.y > 0.0 && abs(p.x - 0.5) < 0.3 && abs(p.z + 0.5) < 0.12) color = vec3(1.25);
        } else {
          vec2 board = abs(p.xy - vec2(0.3 + 0.4 * chance, 0.62));
          if (board.x < 0.17 && board.y < 0.13) color = vec3(0.82, 0.84, 0.85);
        }
        // A desk with a screen, standing half way into the room
        float near = -0.55 / ray.z;
        vec2 q = start.xy + ray.xy * near;
        if (near > 0.0 && near < hit) {
          float left = 0.12 + 0.3 * hash2(room + 3.0);
          bool isDesk = q.y > 0.0 && q.x > left && q.x < left + 0.46
            && (abs(q.y - 0.31) < 0.018 || (q.y < 0.31 && (q.x < left + 0.03 || q.x > left + 0.43)));
          bool isScreen = abs(q.x - left - 0.22) < 0.09 && abs(q.y - 0.42) < 0.07;
          if (isDesk) color = vec3(0.30, 0.27, 0.24);
          if (isScreen) color = vec3(0.13, 0.17, 0.21);
        }
        color *= lit * mix(1.0, 0.72, -p.z);
        // Glass: at a flat angle it shows the bright room on this side instead.
        float flatness = pow(1.0 - abs(normalize(way).z), 3.0);
        color = mix(color, vec3(0.80, 0.86, 0.90), 0.45 + 0.4 * flatness);
        gl_FragColor = vec4(color, 1.0);
        #include <fog_fragment>
      }`,
    fog: true,
  });
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), material);
}
