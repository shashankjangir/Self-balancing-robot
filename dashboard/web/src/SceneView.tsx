import {Button} from '@astryxdesign/core/Button';
import {Text} from '@astryxdesign/core/Text';
import {useEffect, useRef, useState} from 'react';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import type {Geom, Scene, Simulation} from './simulation';

/** Longest force arrow, in metres. */
const ARROW = 0.6;

function shapeOf({shape, size: [a, b, c]}: Geom): THREE.BufferGeometry {
  // MuJoCo gives half sizes, and its capsules and cylinders point along z, not y.
  switch (shape) {
    case 'box': return new THREE.BoxGeometry(2 * a, 2 * b, 2 * c);
    case 'sphere': return new THREE.SphereGeometry(a, 32, 20);
    case 'ellipsoid': return new THREE.SphereGeometry(1, 32, 20).scale(a, b, c);
    case 'capsule': return new THREE.CapsuleGeometry(a, 2 * b, 8, 24).rotateX(Math.PI / 2);
    case 'cylinder': return new THREE.CylinderGeometry(a, a, 2 * b, 40).rotateX(Math.PI / 2);
    case 'plane': return new THREE.PlaneGeometry(2 * (a || 5), 2 * (b || 5));
    default: throw new Error(`Cannot draw a ${shape}`);
  }
}

/** The moving system in 3D. Drag to orbit, scroll to zoom. */
export function SceneView({sim, scene}: {sim: Simulation; scene: Scene}) {
  const host = useRef<HTMLDivElement>(null);
  const resetView = useRef(() => {});
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const element = host.current!;
    const style = getComputedStyle(element);
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({antialias: true, alpha: true});
    } catch {
      setFailed(true);
      return;
    }
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.domElement.setAttribute('role', 'img');
    renderer.domElement.setAttribute('aria-label', '3D view of the simulation');
    element.append(renderer.domElement);

    const world = new THREE.Scene();
    world.add(new THREE.HemisphereLight(0xffffff, 0xdfe6ec, 2.6));
    const lamp = new THREE.DirectionalLight(0xffffff, 1.2);
    lamp.position.set(-1, -3, 4);
    world.add(lamp);

    const drive = new THREE.Group();
    const paint = new THREE.MeshBasicMaterial({
      color: style.getPropertyValue('--part-drive').trim(), depthTest: false, transparent: true,
    });
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 1, 16).translate(0, 0.5, 0), paint);
    const head = new THREE.Mesh(new THREE.ConeGeometry(0.032, 0.07, 24).translate(0, 0.035, 0), paint);
    drive.add(shaft, head);
    drive.renderOrder = shaft.renderOrder = head.renderOrder = 1;
    world.add(drive);

    const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 50);
    camera.up.set(0, 0, 1);
    const orbit = new OrbitControls(camera, renderer.domElement);
    orbit.minDistance = 0.5;
    orbit.maxDistance = 12;
    let moved = false;
    let shownHeight = 0;

    const draw = () => renderer.render(world, camera);
    const fit = () => {
      const [x, y, z] = scene.view.centre;
      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const distance = Math.max(sim.frame?.height ?? 0, scene.view.width / camera.aspect) / 2 / half;
      const from = new THREE.Vector3(0, -1, 0.12).normalize().multiplyScalar(distance * 1.04);
      camera.position.set(x, y, z).add(from);
      orbit.target.set(x, y, z);
      orbit.update();
    };
    resetView.current = () => {
      moved = false;
      fit();
      draw();
    };
    orbit.addEventListener('start', () => (moved = true));
    orbit.addEventListener('change', draw);

    const sizer = new ResizeObserver(() => {
      const {clientWidth: width, clientHeight: height} = element;
      if (!width || !height) return;
      renderer.setSize(width, height);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      if (!moved) fit();
      draw();
    });
    sizer.observe(element);

    const parts: {mesh: THREE.Mesh; key: string}[] = [];
    const axis = new THREE.Vector3(...scene.drive.axis);
    const up = new THREE.Vector3(0, 1, 0);
    const show = () => {
      const frame = sim.frame;
      if (!frame) return;
      frame.geoms.forEach((geom, i) => {
        const key = geom.shape + geom.size;
        let part = parts[i];
        if (!part) {
          const [r, g, b, a] = geom.rgba;
          const material = new THREE.MeshStandardMaterial({roughness: 0.6, opacity: a, transparent: a < 1});
          material.color.setRGB(r, g, b, THREE.SRGBColorSpace);
          part = parts[i] = {mesh: new THREE.Mesh(shapeOf(geom), material), key};
          world.add(part.mesh);
        } else if (part.key !== key) {
          part.mesh.geometry.dispose();
          part.mesh.geometry = shapeOf(geom);
          part.key = key;
        }
        part.mesh.position.set(...geom.pos);
        const [w, x, y, z] = geom.quat;
        part.mesh.quaternion.set(x, y, z, w);
      });
      if (frame.height !== shownHeight) {
        shownHeight = frame.height;
        if (!moved) fit();
      }
      const push = frame.readings[scene.drive.id] ?? 0;
      const length = (Math.abs(push) / scene.drive.max) * ARROW;
      drive.visible = length > 0.002;
      drive.position.set(...frame.anchor);
      drive.quaternion.setFromUnitVectors(up, axis.clone().multiplyScalar(Math.sign(push) || 1));
      shaft.scale.y = Math.max(length, 0.001);
      head.position.y = length;
      draw();
    };
    show();
    const unsubscribe = sim.onFrame(show);

    return () => {
      unsubscribe();
      sizer.disconnect();
      orbit.dispose();
      for (const mesh of [shaft, head, ...parts.map(p => p.mesh)]) {
        mesh.geometry.dispose();
        (mesh.material as THREE.Material).dispose();
      }
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [sim, scene]);

  return (
    <div className="view" ref={host}>
      {failed ? (
        <div className="view-failed">
          <Text>This browser could not start 3D graphics (WebGL). The plots and controls still work.</Text>
        </div>
      ) : (
        <div className="view-reset">
          <Button size="sm" label="Reset view" onClick={() => resetView.current()} />
        </div>
      )}
    </div>
  );
}
