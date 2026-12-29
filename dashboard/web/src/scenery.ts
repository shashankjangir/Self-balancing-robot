import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {Reflection} from './reflection';
import {windowOnRooms} from './rooms';
import type {Frame, Scene} from './simulation';
import {dice, stockShelves} from './stock';
import type {Surfaces} from './surfaces';

/** The colour that the far distance fades into. */
export const HAZE = '#e9eef2';

function paint(width: number, height: number, draw: (context: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  draw(canvas.getContext('2d')!);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

type Box = {at: [number, number, number]; size: [number, number, number]; color: string};

/** Collects still objects and turns them into one mesh per material, so that drawing stays cheap. */
class Still {
  readonly group = new THREE.Group();
  private shapes = new Map<THREE.Material, THREE.BufferGeometry[]>();

  add(material: THREE.Material, shape: THREE.BufferGeometry, x: number, y: number, z: number) {
    shape.translate(x, y, z);
    const others = this.shapes.get(material);
    if (others) others.push(shape);
    else this.shapes.set(material, [shape]);
  }

  /** A box by its size and the middle of its underside. */
  box(material: THREE.Material, w: number, d: number, h: number, x: number, y: number, z: number) {
    this.add(material, new THREE.BoxGeometry(w, d, h), x, y, z + h / 2);
  }

  /** An upright cylinder standing on z. */
  rod(material: THREE.Material, radius: number, h: number, x: number, y: number, z: number) {
    this.add(material, new THREE.CylinderGeometry(radius, radius, h, 24).rotateX(Math.PI / 2), x, y, z + h / 2);
  }

  /** A flat picture. It faces up, or towards the viewer in front. One that glows takes no shadows:
   *  the bench would leave a gloomy one on the wall. */
  picture(texture: THREE.Texture, w: number, h: number, at: [number, number, number], isUpright: boolean, glow = 0) {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshStandardMaterial({
        map: texture, roughness: 0.9, emissive: '#fff', emissiveMap: texture, emissiveIntensity: glow,
      }),
    );
    if (isUpright) mesh.rotateX(Math.PI / 2);
    mesh.position.set(...at);
    mesh.receiveShadow = !glow;
    this.group.add(mesh);
  }

  /** Boxes of many sizes and colours, drawn with one call: each is the same cube, stretched. */
  boxes(list: Box[]) {
    const mesh = new THREE.InstancedMesh(
      new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({roughness: 0.75}), list.length,
    );
    const place = new THREE.Matrix4();
    const color = new THREE.Color();
    list.forEach(({at, size}, i) => {
      mesh.setMatrixAt(i, place.makeScale(...size).setPosition(...at));
      mesh.setColorAt(i, color.set(list[i].color));
    });
    mesh.castShadow = mesh.receiveShadow = true;
    this.group.add(mesh);
  }

  finish() {
    for (const [material, shapes] of this.shapes) {
      const mesh = new THREE.Mesh(mergeGeometries(shapes), material);
      shapes.forEach(shape => shape.dispose());
      mesh.castShadow = mesh.receiveShadow = true;
      this.group.add(mesh);
    }
    return this.group;
  }
}

const matt = (color: string, roughness = 0.8) => new THREE.MeshStandardMaterial({color, roughness});
const materials = (surfaces: Surfaces) => ({
  wood: new THREE.MeshStandardMaterial({color: '#d8c09a', roughness: 0.72, map: surfaces.wood, normalMap: surfaces.relief('wood', 1.5, 1, 1.2)}),
  steel: new THREE.MeshStandardMaterial({
    color: '#aeb8c0', roughness: 0.55, metalness: 0.7, roughnessMap: surfaces.picture('brushed', 1, 1),
  }),
  shell: matt('#cfd7dd', 0.6),
  dark: matt('#46525d', 0.7),
  screen: matt('#22303c', 0.3),
  card: matt('#d5cab5', 0.95),
});
type Materials = ReturnType<typeof materials>;

/** Shelves against a wall, by the middle of their underside. Quiet colours only: the bright ones belong
 *  to the parts of the machines and their plots. */
function shelves(set: Still, columns: number, rows: number, cell: [number, number, number], at: [number, number, number], seed: number) {
  const [w, d, h] = cell;
  const [x, y, z] = at;
  const roll = dice(seed + 1);
  const pick = (colors: string[]) => colors[Math.floor(roll() * colors.length)];
  const list: Box[] = [];
  const width = columns * w;
  const board = 0.05 * h;
  const add = (cx: number, cy: number, cz: number, sw: number, sd: number, sh: number, color: string) =>
    list.push({at: [cx, cy, cz + sh / 2], size: [sw, sd, sh], color});
  const items = stockShelves(columns, rows, seed);
  const frame = '#9aa5ae';
  add(x, y, z - board, width + board, d, board, frame);
  add(x, y, z + rows * h - board, width + board, d, board, frame);
  for (const side of [-1, 1]) add(x + (side * width) / 2, y, z, board, d, rows * h, frame);
  add(x, y + d / 2 - 0.01, z, width, 0.01, rows * h, '#7d8993'); // the back
  items.forEach((item, i) => {
    const column = i % columns;
    const row = Math.floor(i / columns);
    const cx = x + (column + 0.5) * w - width / 2;
    const cz = z + row * h;
    const front = y - d / 2;
    if (row && item !== 'tall-top') add(cx, y, cz - board, w, d, board, frame);
    if (column && item !== 'wide-right') add(cx - w / 2, y, cz, board, d, h, frame);
    if (item === 'bin') {
      const color = pick(['#c4ccd2', '#aeb8c0', '#8d99a3', '#d4cdbd']);
      add(cx, y, cz, 0.78 * w, 0.86 * d, 0.62 * h, color);
      add(cx, front + 0.07 * d, cz + 0.2 * h, 0.34 * w, 0.012, 0.18 * h, '#f0f2f3'); // its label
    } else if (item === 'carton') {
      const size = 0.55 + 0.3 * roll();
      add(cx, y, cz, size * w, 0.8 * d, size * 0.85 * h, pick(['#c9b99b', '#bba985', '#d2c5ab']));
    } else if (item === 'books') {
      let left = cx - 0.4 * w;
      while (left < cx + 0.3 * w) {
        const thick = (0.06 + 0.07 * roll()) * w;
        add(left + thick / 2, y, cz, 0.92 * thick, 0.6 * d, (0.55 + 0.25 * roll()) * h, pick(['#5d6b77', '#8a7f6c', '#a9b2b9', '#6f7a70', '#c8c2b4']));
        left += thick;
      }
    } else if (item === 'wide-left') {
      add(cx + w / 2, y, cz, 1.8 * w, 0.9 * d, 0.72 * h, pick(['#b4bec6', '#98a4ae']));
      add(cx + w / 2, front + 0.04 * d, cz + 0.36 * h, 0.4 * w, 0.014, 0.07 * h, '#46525d'); // its handle
    } else if (item === 'tall-bottom') {
      add(cx, y, cz, 0.7 * w, 0.8 * d, 1.7 * h, pick(['#59656f', '#a49a86']));
    }
  });
  set.boxes(list);
}

/** A framed window in a wall, with rooms behind it. */
function glazing(set: Still, m: Materials, w: number, h: number, across: number, up: number, at: [number, number, number]) {
  const [x, y, z] = at;
  const glass = windowOnRooms(w, h, across, up, (1.3 * w) / across);
  glass.rotateX(Math.PI / 2);
  glass.position.set(...at);
  set.group.add(glass);
  const bar = 0.03;
  for (let i = 0; i <= across; i++) set.box(m.shell, bar, bar, h + bar, x + (i / across - 0.5) * w, y, z - (h + bar) / 2);
  for (let i = 0; i <= up; i++) set.box(m.shell, w, bar, bar, x, y, z + (i / up - 0.5) * h - bar / 2);
}

/** A rubber mat with raised studs. The studs are real: the picture of heights pushes the surface up. */
function studdedMat(set: Still, w: number, d: number, x: number, y: number, z: number, stud: number) {
  const heights = paint(64, 64, c => {
    const dome = c.createRadialGradient(32, 32, 6, 32, 32, 25);
    dome.addColorStop(0, '#fff');
    dome.addColorStop(0.55, '#ddd');
    dome.addColorStop(1, '#000');
    c.fillStyle = '#000';
    c.fillRect(0, 0, 64, 64);
    c.fillStyle = dome;
    c.fillRect(0, 0, 64, 64);
  });
  heights.colorSpace = THREE.NoColorSpace;
  heights.wrapS = heights.wrapT = THREE.RepeatWrapping;
  heights.repeat.set(Math.round(w / stud), Math.round(d / stud));
  const segments = (length: number) => Math.min(400, Math.round(length / stud) * 7);
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(w, d, segments(w), segments(d)),
    new THREE.MeshStandardMaterial({
      color: '#53616c', roughness: 0.9, displacementMap: heights, displacementScale: 0.2 * stud, bumpMap: heights, bumpScale: 2,
    }),
  );
  mesh.position.set(x, y, z + 0.0015);
  mesh.castShadow = mesh.receiveShadow = true;
  set.group.add(mesh);
}

function pegboard(set: Still, y: number, board: {width: number; bottom: number; height: number}) {
  const holes = paint(64, 64, c => {
    c.fillStyle = '#eef2f5';
    c.fillRect(0, 0, 64, 64);
    c.fillStyle = '#d3dbe1';
    c.beginPath();
    c.arc(32, 32, 5, 0, 2 * Math.PI);
    c.fill();
  });
  holes.wrapS = holes.wrapT = THREE.RepeatWrapping;
  holes.repeat.set(Math.round(board.width / 0.05), Math.round(board.height / 0.05));
  set.picture(holes, board.width, board.height, [0, y - 0.01, board.bottom + board.height / 2], true, 0.3);
}

/** Polish on a surface at height z. */
function shine(set: Still, w: number, d: number, x: number, y: number, z: number, strength: number, isEndless = false) {
  const reflection = new Reflection(w, d, x, y, z, strength, isEndless);
  reflection.mesh.userData.reflection = reflection;
  set.group.add(reflection.mesh);
}

/** A table by its size and the middle of its front edge, with its top surface at z. */
function table(set: Still, m: Materials, w: number, d: number, x: number, front: number, z: number, floor: number) {
  set.box(m.wood, w, d, 0.05, x, front + d / 2, z - 0.05);
  for (const side of [-1, 1]) {
    for (const y of [front + 0.08, front + d - 0.08]) {
      set.box(m.steel, 0.05, 0.05, z - 0.05 - floor, x + side * (w / 2 - 0.1), y, floor);
    }
  }
  set.box(m.steel, w - 0.2, 0.04, 0.04, x, front + d - 0.08, floor + 0.25);
}

function powerSupply(set: Still, m: Materials, x: number, y: number, z: number, scale = 1) {
  const s = scale;
  set.box(m.shell, 0.24 * s, 0.2 * s, 0.13 * s, x, y, z + 0.008);
  set.box(m.screen, 0.1 * s, 0.004, 0.045 * s, x - 0.045 * s, y - 0.1 * s, z + 0.07 * s);
  for (const [dx, dz] of [[0.045, 0.09], [0.09, 0.09]]) {
    set.add(m.dark, new THREE.CylinderGeometry(0.014 * s, 0.014 * s, 0.014, 20), x + dx * s, y - 0.105 * s, z + dz * s);
  }
  for (const dx of [-0.08, -0.03, 0.02]) {
    set.add(m.dark, new THREE.CylinderGeometry(0.008 * s, 0.008 * s, 0.016, 16), x + dx * s, y - 0.105 * s, z + 0.035 * s);
  }
}

function drawers(set: Still, m: Materials, x: number, y: number, z: number, scale = 1) {
  const s = scale;
  set.box(m.shell, 0.26 * s, 0.18 * s, 0.24 * s, x, y, z);
  for (let row = 0; row < 3; row++) {
    for (const dx of [-0.062, 0.062]) {
      set.box(m.steel, 0.11 * s, 0.006, 0.06 * s, x + dx * s, y - 0.092 * s, z + (0.015 + row * 0.075) * s);
      set.box(m.dark, 0.03 * s, 0.01, 0.008 * s, x + dx * s, y - 0.096 * s, z + (0.04 + row * 0.075) * s);
    }
  }
}

/** A ruler from -length/2 to length/2: a mark every small step, a number every large one. */
function ruler(length: number, height: number, small: number, large: number, name: (at: number) => string) {
  const width = 4096;
  const tall = Math.round((width * height) / length);
  return paint(width, tall, c => {
    c.fillStyle = '#f4f1e8';
    c.fillRect(0, 0, width, tall);
    c.fillStyle = '#33414d';
    c.font = `600 ${Math.round(tall * 0.56)}px system-ui, sans-serif`;
    c.textAlign = 'center';
    c.textBaseline = 'bottom';
    const count = Math.floor(length / 2 / small);
    for (let i = -count; i <= count; i++) {
      const x = width * (0.5 + (i * small) / length);
      const isLarge = i % Math.round(large / small) === 0;
      c.fillRect(x - 2, 0, 4, tall * (isLarge ? 0.36 : 0.24));
      if (isLarge && Math.abs(i * small) < length / 2 - height) c.fillText(name(i * small), x, tall * 0.99);
    }
  });
}

/** A rail along x at z = 0, held at its ends in front of a bench so that a pole can hang below it. */
function railBench(set: Still, m: Materials, frame: Frame) {
  const half = frame.geoms.find(g => g.name === 'rail')?.size[1] ?? 1.1;
  const floor = -1.35;
  const top = -0.13;
  const front = 0.07;
  const width = 2 * half + 1.3;
  const back = front + 1.05;
  pegboard(set, back, {width: 1.1 * half, bottom: top + 0.2, height: 1.1});
  for (const side of [-1, 1]) glazing(set, m, 0.75 * half, 0.62, 2, 1, [side * 1.1 * half, back - 0.02, top + 0.95]);
  table(set, m, width, 0.85, 0, front, top, floor);
  // Low enough to leave the space free in which the poles hang.
  const rows = Math.max(1, Math.floor((-0.42 * frame.height - floor - 0.05) / 0.21));
  shelves(set, Math.round((width - 0.4) / 0.19), rows, [0.19, 0.34, 0.21], [0, front + 0.55, floor + 0.05], 11);
  studdedMat(set, 1.1, 0.4, 0, front + 0.42, top, 0.02);
  shine(set, width, 0.85, 0, front + 0.425, top, 0.3);
  for (const side of [-1, 1]) {
    const x = side * (half + 0.045);
    set.box(m.dark, 0.04, 0.16, 0.05, x, 0.06, -0.025);
    set.box(m.dark, 0.04, 0.06, -top, x, 0.11, top);
    set.box(m.steel, 0.12, 0.12, 0.012, x, 0.15, top);
  }
  const length = 2 * half;
  const label = (at: number) => (at ? `${at.toFixed(1).replace('-', '−')} m` : '0');
  set.picture(ruler(length, 0.05, 0.1, 0.5, label), length, 0.05, [0, front - 0.002, top - 0.025], true);
  powerSupply(set, m, half + 0.3, 0.42, top);
  drawers(set, m, -half - 0.3, 0.6, top);
}

/** A bench top at z = 0 with room for a machine in the middle. */
function flatBench(set: Still, m: Materials, scene: Scene) {
  const floor = -0.9;
  const clear = scene.view.width / 2;
  const s = Math.min(1, scene.view.width);
  const back = clear + 0.55 * s;
  pegboard(set, back + 0.12, {width: 2 * clear + 0.35, bottom: 0.12, height: 0.95});
  for (const side of [-1, 1]) glazing(set, m, 0.6, 0.62, 2, 2, [side * (clear + 0.55), back + 0.1, 0.45]);
  table(set, m, 2 * clear + 1.5, back + clear + 0.25, 0, -clear - 0.25, 0, floor);
  shelves(set, 8, 3, [0.21, 0.34, 0.24], [0, 0.35, floor + 0.05], 5);
  studdedMat(set, 0.36 * s, 0.3 * s, clear + 0.22 * s, clear + 0.08 * s, 0, 0.012);
  shine(set, 2 * clear + 1.5, back + clear + 0.25, 0, (back - clear - 0.25) / 2, 0, 0.3);
  powerSupply(set, m, clear + 0.22 * s, clear + 0.1 * s, 0, s);
  drawers(set, m, -clear - 0.22 * s, clear + 0.2 * s, 0, s);
  set.picture(
    ruler(0.3, 0.03, 0.01, 0.05, at => String(Math.round(at * 100 + 15))), 0.3, 0.03,
    [0, -clear - 0.03, 0.002], false,
  );
}

/** Where a floor robot starts: a cross, just above the floor. */
function startMark(set: Still) {
  const cross = matt('#17324d');
  for (const [w, d] of [[0.3, 0.014], [0.014, 0.3]]) {
    const arm = new THREE.Mesh(new THREE.PlaneGeometry(w, d), cross);
    arm.position.z = 0.0015;
    arm.receiveShadow = true;
    set.group.add(arm);
  }
}

/** The room that all systems share: x from LEFT to RIGHT, the back wall at BACK, open towards the viewer.
 *  Its floor is at z = 0 and is marked every 0.25 m and every metre. */
const [LEFT, RIGHT, BACK, FRONT, TALL] = [-9.3, 12.5, 1.16, -9, 3.6];

export function buildRoom(surfaces: Surfaces) {
  const set = new Still();
  const m = materials(surfaces);
  const size = 60;
  const metre = 512;
  const tile = paint(metre, metre, c => {
    c.fillStyle = '#e3e8ec';
    c.fillRect(0, 0, metre, metre);
    const line = (at: number, width: number) => {
      c.fillRect(at - width / 2, 0, width, metre);
      c.fillRect(0, at - width / 2, metre, width);
    };
    c.fillStyle = '#cdd6dd';
    for (const at of [0.25, 0.5, 0.75]) line(at * metre, 3);
    c.fillStyle = '#93a3b0';
    line(0, 8); // half of each metre line is on either side of the tile
    line(metre, 8);
  });
  tile.wrapS = tile.wrapT = THREE.RepeatWrapping;
  tile.repeat.set(size, size);
  set.picture(tile, size, size, [0, 0, 0], false);

  // Light from the windows on the left fades across the walls. They are only seen from inside.
  const plaster = paint(256, 16, c => {
    const light = c.createLinearGradient(0, 0, 256, 0);
    light.addColorStop(0, '#ffffff');
    light.addColorStop(0.5, '#f3f6f8');
    light.addColorStop(1, '#e6ebef');
    c.fillStyle = light;
    c.fillRect(0, 0, 256, 16);
  });
  const [wide, deep] = [RIGHT - LEFT, BACK - FRONT];
  set.picture(plaster, wide, TALL, [(LEFT + RIGHT) / 2, BACK, TALL / 2], true, 0.3);
  for (const side of [-1, 1]) {
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(deep, TALL).rotateX(Math.PI / 2), matt('#e9eef1', 0.95));
    panel.rotation.z = (-side * Math.PI) / 2;
    panel.position.set(side < 0 ? LEFT : RIGHT, (BACK + FRONT) / 2, TALL / 2);
    set.group.add(panel);
  }
  set.box(m.shell, wide, 0.02, 0.1, (LEFT + RIGHT) / 2, BACK - 0.01, 0); // skirting board
  shine(set, 30, 30, 1.6, -4, 0, 0.34, true);

  // The right end of the back wall: shelves, then rooms behind glass with a table below.
  shelves(set, 11, 6, [0.36, 0.4, 0.38], [7.4, BACK - 0.23, 0.05], 23);
  glazing(set, m, 2.2, 1.2, 2, 1, [11, BACK - 0.02, 1.95]);
  table(set, m, 2.2, 0.75, 11, BACK - 0.85, 0.85, 0);
  powerSupply(set, m, 11.6, BACK - 0.45, 0.85, 1.2);
  drawers(set, m, 10.4, BACK - 0.35, 0.85, 1.2);
  studdedMat(set, 1.2, 0.8, 11, -0.35, 0, 0.04);
  set.box(m.card, 0.5, 0.4, 0.35, 4.75, 0.75, 0);
  set.box(m.card, 0.36, 0.3, 0.26, 4.72, 0.75, 0.35);
  set.rod(m.wood, 0.17, 0.03, 10.6, -0.3, 0.55);
  set.rod(m.steel, 0.025, 0.55, 10.6, -0.3, 0);
  set.rod(m.steel, 0.17, 0.015, 10.6, -0.3, 0);
  return set.finish();
}

/** The still furniture around one system, in its own coordinates. Nothing here is simulated. */
export function buildStand(scene: Scene, frame: Frame, surfaces: Surfaces) {
  const set = new Still();
  const m = materials(surfaces);
  if (scene.environment === 'floor') startMark(set);
  else if (scene.id === 'ball-and-plate') flatBench(set, m, scene);
  else railBench(set, m, frame);
  return set.finish();
}
