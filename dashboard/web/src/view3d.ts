import gsap from 'gsap';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {Motes, Shafts} from './air';
import {Effects} from './effects';
import {Ink} from './ink';
import type {Look} from './look';
import type {Part} from './parts';
import type {Reflection} from './reflection';
import {calm, type Framing, pace, Rig} from './rig';
import {buildRoom, HAZE} from './scenery';
import type {Simulation, System} from './simulation';
import {Station} from './station';
import {rim, Surfaces} from './surfaces';

const ZOOM = 1.25; // one press of a zoom button
const TURN = 0.12; // rad, one press of an arrow key
const REACH = 20; // m; a drag never goes further than this
const SHADOW_GRID = 0.25; // m; the lamp moves in steps, so that shadows of still things do not shimmer
const SLOW = 30; // ms for one picture; above this the shading is made cheaper

const UP = new THREE.Vector3(0, 0, 1);

/** The view of the whole lab. */
const LAB: Framing = {
  span: 18.5, lowest: 0.02, height: () => 6, wanted: () => new THREE.Vector3(1, -1, 0.9),
  directions: {Front: [0, -1, 0.12], Side: [1, 0, 0.12], Top: [0, -0.001, 1], Reset: [0.05, -1, 0.3]},
};
const LAB_AIR = 4; // m, the scale of the windows' light in that view
const LAB_REACH = 12; // m, how far shadows reach there

type Told = {
  apart: (isApart: boolean) => void;
  lab: (isLab: boolean) => void;
  /** Where each system is in the view of the whole lab, in px from the top left, or null when it is not shown. */
  tags: (places: Map<string, [number, number]> | null) => void;
  choose: (system: string) => void;
};
export type View = ReturnType<typeof createView>;

/** One lab with every system in it. One system at a time is simulated and can be touched; the others
 *  stand as they were left. */
export function createView(element: HTMLElement, sim: Simulation, systems: System[], first: string, look: Look, tell: Told) {
  const style = getComputedStyle(element);
  const token = (name: string) => style.getPropertyValue(name).trim();
  const renderer = new THREE.WebGLRenderer({powerPreference: 'high-performance'});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false; // once for each picture, although the world is drawn several times for it
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'application');
  canvas.setAttribute(
    'aria-label',
    '3D view of the lab. Plus and minus zoom. Shift with the arrow keys turns the view.',
  );
  element.append(canvas);

  const world = new THREE.Scene();
  const maker = new THREE.PMREMGenerator(renderer);
  const box = new RoomEnvironment();
  const surroundings = maker.fromScene(box, 0.04);
  world.environment = surroundings.texture;
  box.dispose();
  maker.dispose();

  const lamp = new THREE.DirectionalLight('#fff6ea'); // the windows, to the front left
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(2048, 2048);
  lamp.shadow.radius = 5;
  lamp.shadow.bias = -0.0004;
  const paper = new THREE.AmbientLight('#ffffff', 0); // ink does not see the room, so it needs its own light
  world.add(lamp, lamp.target, paper);

  // The lab

  const ink = new Ink();
  const surfaces = new Surfaces(() => invalidate());
  const inkAll = (meshes: THREE.Object3D[] = []) => meshes.forEach(mesh => {
    if (mesh instanceof THREE.Mesh && !(mesh.material instanceof THREE.ShaderMaterial)) {
      ink.draw(mesh, !(mesh.geometry instanceof THREE.PlaneGeometry));
    }
  });
  const onShape = (part: Part) => {
    if (look.ink) inkAll(part.meshes);
  };
  const room = buildRoom(surfaces);
  const floor: Reflection = room.getObjectByName('reflection')!.userData.reflection;
  world.add(room);
  const stations = new Map(systems.flatMap(({id, scene, frame}) =>
    (scene && frame ? [[id, new Station(scene, frame, surfaces, token, onShape)] as const] : [])));
  stations.forEach(station => world.add(station.group, station.particles.group));
  let active = stations.get(first) ?? [...stations.values()][0];
  let isLab = false; // looking at the whole lab
  const {scene: {view: {width}}, reach} = active;
  /** What the light depends on. It changes gradually while the camera flies. */
  const near = {wide: width, reach};

  // Camera

  const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 80);
  camera.up.copy(UP);
  const orbit = new OrbitControls(camera, canvas);
  orbit.rotateSpeed = 0.5;
  const rig = new Rig(camera, orbit, active.framing, () => invalidate());

  // Drawing. Nothing is drawn while nothing changes.

  const air = {toLight: new THREE.Matrix3(), wide: near.wide};
  const shafts = new Shafts(camera, lamp, air);
  const motes = new Motes(air);
  world.add(motes.points);
  const effects = new Effects(renderer, world, camera, token('--color-accent'), shafts);
  const mirrors = [floor, ...[...stations.values()].flatMap(s => s.reflection ?? [])];
  let queued = 0;
  let last = 0;
  const isPolished = () => look.reflection && !look.plain && !look.ink;
  const times: number[] = []; // ms between pictures while only the camera moves
  const invalidate = () => (queued ||= requestAnimationFrame(draw));
  /** Shade more cheaply on a computer that cannot keep up. */
  const watchSpeed = (passed: number) => {
    if (!rig.isMoving || times.length > 40) return;
    times.push(passed);
    if (times.length < 40) return;
    // The first pictures also prepare the materials.
    if (times.slice(12).sort((a, b) => a - b)[14] > SLOW) {
      effects.simplify();
      mirrors.forEach(mirror => mirror.simplify(canvas.width, canvas.height));
    }
  };
  const light3d = () => {
    const {target, shadow} = lamp;
    target.position.copy(orbit.target).divideScalar(SHADOW_GRID).round().multiplyScalar(SHADOW_GRID);
    const toLamp = new THREE.Vector3(-1.1, -1.5, 2.6).applyAxisAngle(UP, THREE.MathUtils.degToRad(look.from)).normalize();
    const across = new THREE.Vector3().crossVectors(UP, toLamp).normalize();
    const upwards = new THREE.Vector3().crossVectors(toLamp, across);
    air.toLight.set(...across.toArray(), ...upwards.toArray(), ...toLamp.toArray());
    lamp.position.copy(toLamp).multiplyScalar(2 * near.reach + 2).add(target.position);
    const half = near.reach;
    Object.assign(shadow.camera, {left: -half, right: half, top: half, bottom: -half, near: 0.1, far: 4 * half + 6});
    shadow.camera.updateProjectionMatrix();
    shadow.normalBias = 0.0042 * near.wide;
    const distance = camera.position.distanceTo(orbit.target);
    shafts.set('middle', distance);
    shafts.set('wide', near.wide);
    motes.update(active.frame.time, orbit.target, canvas.height, near.wide);
    if (world.fog instanceof THREE.Fog) {
      world.fog.near = distance + 4;
      world.fog.far = distance + 24;
    }
  };
  /** Only the surface that matters now is a mirror: the floor, or the bench of this system. */
  const mirror = () => {
    const now = (!isLab && active.reflection) || floor;
    mirrors.forEach(one => (one.mesh.visible = one === now && isPolished()));
    if (!now.mesh.visible) return;
    const {z} = now.mesh.getWorldPosition(new THREE.Vector3());
    now.mesh.visible = camera.position.z > z + 0.01; // from below there is nothing to see
    if (now.mesh.visible) now.draw(renderer, world, camera, [motes.points, ...active.markers]);
  };
  const tag = () => {
    if (!isLab) return;
    const {clientWidth, clientHeight} = canvas;
    const places = new Map<string, [number, number]>();
    stations.forEach(({zone}, id) => {
      const at = new THREE.Vector3((zone.min.x + zone.max.x) / 2, zone.min.y, zone.max.z + 0.25).project(camera);
      places.set(id, [((at.x + 1) / 2) * clientWidth, ((1 - at.y) / 2) * clientHeight]);
    });
    tell.tags(places);
  };
  const draw = () => {
    cancelAnimationFrame(queued);
    queued = 0;
    const now = performance.now();
    watchSpeed(now - last);
    const elapsed = Math.min((now - last) / 1000, 0.05);
    last = now;
    // While a part is held the camera waits, or the held point would run away from the pointer.
    const isBehind = rig.update(elapsed, !held);
    if (held?.isNew) sendDrag();
    camera.updateMatrixWorld();
    sim.heading = Math.atan2(camera.position.y - orbit.target.y, camera.position.x - orbit.target.x);
    light3d();
    // Keep the training feed responsive even on integrated graphics.
    const live = Boolean(active.frame.attempt || active.frame.navigation);
    renderer.shadowMap.enabled = !live;
    renderer.shadowMap.needsUpdate = !live;
    if (live) {
      mirrors.forEach(m => (m.mesh.visible = false));
      renderer.setRenderTarget(null);
      renderer.render(world, camera);
    } else {
      mirror();
      effects.draw();
    }
    tag();
    if (isBehind) invalidate();
  };
  orbit.addEventListener('change', invalidate);

  /** Draw everything the way `look` says now. */
  const showLook = () => {
    const isEmpty = look.plain;
    world.background = new THREE.Color(isEmpty ? token('--view-paper') : HAZE);
    world.fog = isEmpty ? null : new THREE.Fog(HAZE);
    lamp.intensity = (look.ink ? 1.5 : 2.1) * look.light;
    paper.intensity = look.ink ? 1.9 * look.light : 0;
    world.environmentIntensity = 0.5 * look.light;
    room.visible = !isEmpty;
    ink.clear();
    if (look.ink) inkAll(room.children);
    stations.forEach(station => {
      // The plain view shows one system and nothing else, unless it is a view of them all.
      const isAlone = isEmpty && !isLab;
      station.group.visible = station.particles.group.visible = !isAlone || station === active;
      station.stand.visible = !isEmpty;
      station.parts.forEach((part, i) => {
        const {shape, rgba} = station.frame.geoms[i];
        part.mesh.visible = shape === 'plane' ? isAlone : rgba[3] !== 0;
        if (look.ink) inkAll(part.meshes);
      });
      if (look.ink) inkAll(station.stand.children);
      station.particles.show(look);
    });
    // Windows and polish are light, and an ink drawing has none.
    [room, ...[...stations.values()].map(s => s.stand)].forEach(group => group.children.forEach(thing => {
      if (thing instanceof THREE.Mesh && thing.material instanceof THREE.ShaderMaterial) thing.visible = !look.ink;
    }));
    motes.points.visible = look.shafts && !isEmpty && !look.ink;
    rim.value = look.rim ? 0.4 : 0;
    effects.use(look);
    invalidate();
  };

  // The system that is being simulated

  let isRunning = false;
  let isClosing = false;
  /** Lamps on the machine are lit while the simulation runs. */
  const showRunning = (running: boolean) => {
    isRunning = running;
    const station = active;
    gsap.to(station.lamps, {
      amount: running ? 1 : 0, duration: pace(0.25), ease: 'power2.out', overwrite: true, onUpdate: () => {
        station.shine(station.lamps.amount);
        invalidate();
      },
    });
  };
  const show = () => {
    const {frame} = sim;
    if (!frame || sim.state.scene?.id !== active.scene.id) return invalidate();
    active.frame = frame;
    // Play puts it together. Frames that were on their way when it was paused do not count.
    if (frame.running && !isRunning && active.apart.amount && !isClosing) takeApart(false);
    if (frame.running !== isRunning) showRunning(frame.running);
    active.show(look);
    shafts.set('clock', frame.time);
    draw();
  };
  const moveApart = (station: Station, to: number, seconds: number, ease: string) =>
    gsap.to(station.apart, {
      amount: to, duration: pace(seconds), ease, overwrite: true,
      onUpdate: () => {
        station.place();
        invalidate();
      },
      onComplete: () => {
        if (station === active) isClosing = false;
        station.place();
        invalidate();
      },
    });
  const takeApart = (isWanted: boolean) => {
    if (isWanted) {
      if (isLab) go(active.scene.id);
      release();
      light(null);
      if (sim.frame?.running) sim.send({type: 'run', running: false});
      active.markers.forEach(marker => (marker.visible = false));
    }
    isClosing = !isWanted;
    // Going together is quicker, and quicker still when the simulation is already running.
    moveApart(active, isWanted ? 1 : 0, isWanted ? 0.8 : sim.frame?.running ? 0.25 : 0.5, isWanted ? 'power3.out' : 'power3.inOut');
    tell.apart(isWanted);
  };

  // Going from one system to another

  const setLab = (next: boolean) => {
    if (isLab === next) return;
    isLab = next;
    ink.setFine(next);
    tell.lab(next);
    if (!next) tell.tags(null);
    if (look.plain) showLook();
  };
  const fly = (name?: string, isInstant = calm.matches) => {
    const goal = isLab ? {wide: LAB_AIR, reach: LAB_REACH} : {wide: active.scene.view.width, reach: active.reach};
    rig.travel(isLab ? LAB : active.framing, name, isInstant);
    shafts.set('floorAt', isLab ? 0 : active.group.position.z + (active.reflection?.mesh.position.z ?? 0));
    gsap.to(near, {...goal, duration: isInstant ? 0 : 1.2, ease: 'power2.inOut', overwrite: true, onUpdate: invalidate});
    invalidate();
  };
  /** Turn to a system. The page opens it in the simulation at the same time. */
  const go = (id: string) => {
    const next = stations.get(id);
    if (!next || (next === active && !isLab)) return;
    release();
    light(null);
    if (next !== active) {
      active.rest();
      if (active.apart.amount) {
        moveApart(active, 0, 0.5, 'power3.inOut');
        tell.apart(false);
      }
      isRunning = isClosing = false;
      active = next;
    }
    setLab(false);
    if (look.plain) showLook();
    fly();
  };
  const showLab = () => {
    release();
    light(null);
    setLab(true);
    fly();
  };

  // Dragging parts

  const ray = new THREE.Raycaster();
  let held: {
    pointer: number; plane: THREE.Plane; isOnFloor: boolean; to: THREE.Vector3; x: number; y: number;
    isNew: boolean;
  } | null = null;
  let lit: Part | null = null;

  const aim = (x: number, y: number) => {
    const box = canvas.getBoundingClientRect();
    const spot = new THREE.Vector2(((x - box.left) / box.width) * 2 - 1, 1 - ((y - box.top) / box.height) * 2);
    ray.setFromCamera(spot, camera);
  };
  /** The part under the pointer. Near misses count too, because poles are thin and fingers are not. */
  const find = (event: PointerEvent) => {
    // While apart the parts are not where the simulation has them, and from far away they are too small.
    if (active.frame.attempt || isLab || active.apart.amount) return null;
    const {parts, scene} = active;
    const meshes = scene.grabbable.flatMap(i => (parts[i]?.mesh.visible ? [parts[i].mesh] : []));
    const slack = event.pointerType === 'touch' ? 16 : 5;
    for (let i = 0; i < 9; i++) {
      const angle = (i * Math.PI) / 4;
      const radius = i ? slack : 0;
      aim(event.clientX + radius * Math.cos(angle), event.clientY + radius * Math.sin(angle));
      const [hit] = ray.intersectObjects(meshes, false);
      if (hit) return {part: hit.object.userData.part as Part, point: hit.point};
    }
    return null;
  };
  const light = (part: Part | null) => {
    if (part === lit) return;
    lit?.highlight(false);
    part?.highlight(true);
    effects.select(part ? part.meshes : []);
    lit = part;
    canvas.style.cursor = part ? 'grab' : '';
    invalidate();
  };
  const planeThrough = (point: THREE.Vector3, isOnFloor: boolean) =>
    new THREE.Plane().setFromNormalAndCoplanarPoint(
      isOnFloor ? UP : camera.getWorldDirection(new THREE.Vector3()), point,
    );
  const sendDrag = () => {
    if (!held) return;
    held.isNew = false;
    aim(held.x, held.y);
    const to = ray.ray.intersectPlane(held.plane, new THREE.Vector3());
    if (!to || to.distanceTo(orbit.target) > REACH) return; // above the horizon
    held.to = to;
    sim.send({type: 'drag', to: to.clone().sub(active.group.position).toArray()});
  };
  const release = () => {
    if (!held) return;
    const {pointer} = held;
    held = null;
    if (canvas.hasPointerCapture(pointer)) canvas.releasePointerCapture(pointer);
    orbit.enabled = true;
    canvas.style.cursor = '';
    light(null);
    // After a change of system the server has already let go.
    if (sim.state.scene?.id === active.scene.id) sim.send({type: 'release'});
    invalidate();
  };
  /** The system under the pointer in the view of the whole lab. */
  const station = (event: PointerEvent) => {
    aim(event.clientX, event.clientY);
    const hits = [...stations].flatMap(([id, {zone}]) => {
      const at = ray.ray.intersectBox(zone, new THREE.Vector3());
      return at ? [{id, far: at.distanceTo(camera.position)}] : [];
    });
    return hits.sort((a, b) => a.far - b.far)[0]?.id ?? null;
  };
  let pressed: {x: number; y: number} | null = null; // in the view of the whole lab
  const press = (event: PointerEvent) => {
    if (held || event.button !== 0 || !event.isPrimary) return;
    pressed = isLab ? {x: event.clientX, y: event.clientY} : null;
    const found = find(event);
    if (!found) return;
    const isOnFloor = event.shiftKey && !active.isFlat;
    orbit.enabled = false; // this runs before the orbit controls hear of the press
    canvas.setPointerCapture(event.pointerId);
    held = {
      pointer: event.pointerId, plane: planeThrough(found.point, isOnFloor), isOnFloor, to: found.point,
      x: event.clientX, y: event.clientY, isNew: false,
    };
    light(found.part);
    canvas.style.cursor = 'grabbing';
    sim.send({type: 'grab', geom: found.part.index, at: found.point.clone().sub(active.group.position).toArray()});
  };
  const move = (event: PointerEvent) => {
    if (!held) {
      if (isLab) canvas.style.cursor = !event.buttons && station(event) ? 'pointer' : '';
      else if (event.pointerType !== 'touch') light(event.buttons ? null : (find(event)?.part ?? null));
      return;
    }
    if (event.pointerId !== held.pointer) return;
    const isOnFloor = event.shiftKey && !active.isFlat;
    if (isOnFloor !== held.isOnFloor) {
      held.isOnFloor = isOnFloor;
      held.plane = planeThrough(held.to, isOnFloor);
    }
    Object.assign(held, {x: event.clientX, y: event.clientY, isNew: true});
    invalidate();
  };
  const lift = (event: PointerEvent) => {
    // A click, and not the end of turning the view.
    if (pressed && event.type === 'pointerup' && Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y) < 5) {
      const id = station(event);
      canvas.style.cursor = '';
      if (id) tell.choose(id);
    }
    pressed = null;
    if (event.pointerId !== held?.pointer) return;
    if (held.isNew) sendDrag();
    release();
  };
  const key = (event: KeyboardEvent) => {
    if (event.key === 'Escape') return release();
    if (event.target !== canvas || event.ctrlKey || event.altKey || event.metaKey) return;
    const turns: Record<string, [number, number]> = {
      ArrowLeft: [-TURN, 0], ArrowRight: [TURN, 0], ArrowUp: [0, TURN], ArrowDown: [0, -TURN],
    };
    if (event.shiftKey && turns[event.key]) rig.turn(...turns[event.key]);
    else if (event.key === '+' || event.key === '=') rig.zoom(1 / ZOOM);
    else if (event.key === '-' || event.key === '_') rig.zoom(ZOOM);
    else return;
    event.preventDefault();
  };
  const leave = () => {
    if (!held) light(null);
  };
  canvas.addEventListener('pointerdown', press, true);
  canvas.addEventListener('pointermove', move);
  canvas.addEventListener('pointerup', lift);
  canvas.addEventListener('pointercancel', lift);
  canvas.addEventListener('lostpointercapture', lift);
  canvas.addEventListener('pointerleave', leave);
  canvas.addEventListener('webglcontextrestored', invalidate);
  addEventListener('keydown', key);
  addEventListener('blur', release);

  const sizer = new ResizeObserver(() => {
    const {clientWidth: width, clientHeight: height} = element;
    if (!width || !height) return;
    const tools = element.querySelector('.view-tools');
    const inset = tools ? Math.min(tools.clientHeight + 16, height * 0.3) : 0;
    element.style.setProperty('--tools-height', `${tools?.clientHeight ?? 0}px`);
    renderer.setSize(width, height);
    effects.resize(width, height);
    mirrors.forEach(one => one.resize(canvas.width, canvas.height));
    ink.resize(width, height);
    rig.resize(width, height, inset);
    draw();
  });
  sizer.observe(element);
  showLook();
  // The first look is at the whole lab. From there the camera goes to the chosen system.
  if (!calm.matches) {
    rig.travel(LAB, 'Reset', true);
    Object.assign(near, {wide: LAB_AIR, reach: LAB_REACH});
  }
  let isIn = false;
  const enter = () => {
    if (isIn) return;
    isIn = true;
    fly();
  };
  const entrance = window.setTimeout(enter, pace(350));
  show();
  const unsubscribe = sim.onFrame(show);

  return {
    look: (name: string) => {
      if (!isLab) return rig.look(name);
      setLab(false);
      fly(name);
    },
    go, showLab,
    zoom: (factor: number) => rig.zoom(factor),
    showLook, takeApart,
    close: () => {
      release();
      unsubscribe();
      sizer.disconnect();
      clearTimeout(entrance);
      gsap.killTweensOf([near, ...[...stations.values()].flatMap(s => [s.apart, s.lamps])]);
      rig.dispose();
      cancelAnimationFrame(queued);
      removeEventListener('keydown', key);
      removeEventListener('blur', release);
      orbit.dispose();
      ink.dispose();
      stations.forEach(one => one.particles.dispose());
      world.traverse(thing => {
        if (thing instanceof THREE.LineSegments) {
          thing.geometry.dispose();
          thing.material.dispose();
        }
        if (!(thing instanceof THREE.Mesh)) return;
        thing.geometry.dispose();
        thing.material.map?.dispose();
        thing.material.displacementMap?.dispose();
        if (thing instanceof THREE.InstancedMesh) thing.dispose();
        thing.material.dispose();
      });
      motes.points.geometry.dispose();
      motes.points.material.dispose();
      mirrors.forEach(one => one.dispose());
      surfaces.dispose();
      lamp.dispose();
      surroundings.dispose();
      effects.dispose();
      renderer.dispose();
      canvas.remove();
    },
  };
}
