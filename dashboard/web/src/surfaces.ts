import * as THREE from 'three';

/** Grey pictures made with EffectCraft; textures/make.jsx has the recipe. */
const FILES = {
  brushed: new URL('../textures/brushed.webp', import.meta.url).href,
  wood: new URL('../textures/wood.webp', import.meta.url).href,
  grain: new URL('../textures/grain.webp', import.meta.url).href,
};

/** How strong the bright edge of every part is. One value for the whole page. */
export const rim = {value: 0};

/** Turns a grey picture of heights into the directions that such a surface faces. */
function slopes(image: HTMLImageElement, steep: number) {
  const {width, height} = image;
  const canvas = document.createElement('canvas');
  Object.assign(canvas, {width, height});
  const c = canvas.getContext('2d', {willReadFrequently: true})!;
  c.drawImage(image, 0, 0);
  const picture = c.getImageData(0, 0, width, height);
  const {data} = picture;
  const heights = new Float32Array(width * height);
  for (let i = 0; i < heights.length; i++) heights[i] = (data[4 * i] / 255) * steep;
  for (let y = 0; y < height; y++) {
    const above = Math.max(0, y - 1) * width;
    const below = Math.min(height - 1, y + 1) * width;
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const across = heights[x ? i - 1 : i] - heights[x < width - 1 ? i + 1 : i];
      const up = heights[below + x] - heights[above + x];
      const scale = 127.5 / Math.sqrt(across * across + up * up + 1);
      data[4 * i] = 127.5 + across * scale;
      data[4 * i + 1] = 127.5 + up * scale;
      data[4 * i + 2] = 127.5 + scale;
      data[4 * i + 3] = 255;
    }
  }
  c.putImageData(picture, 0, 0);
  return canvas;
}

/** Each relief is worked out once and kept for every system. */
const reliefs = new Map<string, Promise<HTMLCanvasElement>>();
function reliefOf(file: string, steep: number) {
  const key = `${file} ${steep}`;
  let relief = reliefs.get(key);
  if (!relief) reliefs.set(key, (relief = new THREE.ImageLoader().loadAsync(file).then(image => slopes(image, steep))));
  return relief;
}

/** Adds what three.js materials lack: a bright edge against the background (Fresnel), and light that
 *  enters a soft plastic and comes out somewhere else (`scatter`, from 0 to 1). */
export function finish(material: THREE.MeshStandardMaterial, scatter = 0) {
  material.onBeforeCompile = shader => {
    shader.uniforms.rim = rim;
    shader.uniforms.scatter = {value: scatter};
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float rim;\nuniform float scatter;')
      .replace('#include <opaque_fragment>', `
        vec3 toEye = normalize(vViewPosition);
        float grazing = pow(1.0 - saturate(dot(normal, toEye)), 4.0);
        float upwards = 0.5 + 0.5 * dot(normal, normalize((viewMatrix * vec4(0.0, 0.0, 1.0, 0.0)).xyz));
        outgoingLight += rim * grazing * upwards * vec3(0.9, 0.97, 1.0);
        #if NUM_DIR_LIGHTS > 0
          vec3 toLamp = directionalLights[0].direction;
          float facing = dot(normal, toLamp);
          float around = saturate((facing + 0.5) / 1.5) - saturate(facing);
          float through = pow(saturate(dot(toEye, -normalize(toLamp + 0.35 * normal))), 3.0);
          outgoingLight += scatter * diffuseColor.rgb * directionalLights[0].color * (0.35 * around + 0.3 * through);
        #endif
        #include <opaque_fragment>`);
  };
  material.customProgramCacheKey = () => 'finish';
  return material;
}

/** The materials that one 3D view shares between its parts and its surroundings. */
export class Surfaces {
  private loader = new THREE.TextureLoader();
  private made = new Map<string, THREE.MeshStandardMaterial>();
  private pictures = new Map<string, THREE.Texture>();

  constructor(private onLoad: () => void) {}

  picture(name: keyof typeof FILES, across: number, up: number) {
    const key = `${name} ${across} ${up}`;
    const known = this.pictures.get(key);
    if (known) return known;
    const texture = this.loader.load(FILES[name], this.onLoad);
    texture.wrapS = texture.wrapT = THREE.MirroredRepeatWrapping; // hides the seams
    texture.repeat.set(across, up);
    texture.anisotropy = 8;
    this.pictures.set(key, texture);
    return texture;
  }

  /** Fine relief made from one of the pictures, as a normal map. */
  relief(name: keyof typeof FILES, across: number, up: number, steep: number) {
    const key = `${name} relief ${across} ${up} ${steep}`;
    const known = this.pictures.get(key);
    if (known) return known;
    const flat = document.createElement('canvas'); // until the picture is here
    flat.width = flat.height = 1;
    const c = flat.getContext('2d')!;
    c.fillStyle = '#8080ff';
    c.fillRect(0, 0, 1, 1);
    const texture = new THREE.CanvasTexture(flat);
    texture.wrapS = texture.wrapT = THREE.MirroredRepeatWrapping;
    texture.repeat.set(across, up);
    texture.anisotropy = 8;
    void reliefOf(FILES[name], steep).then(canvas => {
      texture.dispose(); // its size changes
      texture.image = canvas;
      texture.needsUpdate = true;
      this.onLoad();
    });
    this.pictures.set(key, texture);
    return texture;
  }

  /** Wood grain as a colour: the grey picture, made light so that it only darkens a little. */
  get wood() {
    const texture = new THREE.CanvasTexture(document.createElement('canvas'));
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.wrapS = texture.wrapT = THREE.MirroredRepeatWrapping;
    texture.repeat.set(1.5, 1);
    texture.anisotropy = 8;
    const canvas = texture.image as HTMLCanvasElement;
    canvas.width = canvas.height = 512;
    const c = canvas.getContext('2d')!;
    c.fillStyle = '#ffffff';
    c.fillRect(0, 0, 512, 512);
    new THREE.ImageLoader().load(FILES.wood, image => {
      c.globalAlpha = 0.42;
      c.drawImage(image, 0, 0);
      texture.needsUpdate = true;
      this.onLoad();
    });
    this.pictures.set('wood as a colour', texture);
    return texture;
  }

  private once(name: string, make: () => THREE.MeshStandardMaterial) {
    let material = this.made.get(name);
    if (!material) this.made.set(name, (material = finish(make(), name === 'white' ? 0.7 : 0)));
    return material;
  }

  get metal() {
    return this.once('metal', () => new THREE.MeshStandardMaterial({
      color: '#c3cad0', metalness: 0.85, roughness: 0.55, roughnessMap: this.picture('brushed', 1, 1),
      normalMap: this.relief('brushed', 1, 1, 0.6),
    }));
  }

  get dark() {
    return this.once('dark', () => new THREE.MeshStandardMaterial({
      color: '#2b3138', roughness: 0.62, normalMap: this.relief('grain', 2, 2, 1.6),
    }));
  }

  get rubber() {
    return this.once('rubber', () => new THREE.MeshStandardMaterial({
      color: '#22262b', roughness: 0.92, normalMap: this.relief('grain', 3, 3, 1.6),
    }));
  }

  get brass() {
    return this.once('brass', () => new THREE.MeshStandardMaterial({color: '#d2aa55', metalness: 0.9, roughness: 0.35}));
  }

  get white() {
    return this.once('white', () => new THREE.MeshStandardMaterial({color: '#eef1f3', roughness: 0.5}));
  }

  get glass() {
    return this.once('glass', () => new THREE.MeshStandardMaterial({color: '#10161c', roughness: 0.12, metalness: 0.2}));
  }

  paint(color: string) {
    return this.once(color, () => new THREE.MeshStandardMaterial({color, roughness: 0.5}));
  }

  dispose() {
    this.made.forEach(material => material.dispose());
    this.pictures.forEach(picture => picture.dispose());
  }
}
