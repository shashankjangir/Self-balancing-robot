import {N8AOPostPass} from 'n8ao';
import {
  BlendFunction, BloomEffect, EffectComposer, EffectPass, OutlineEffect, RenderPass, SMAAEffect, ToneMappingEffect,
  ToneMappingMode,
} from 'postprocessing';
import * as THREE from 'three';
import type {Shafts} from './air';
import type {Look} from './look';

/** What happens to a picture after it is drawn: contact shadows, a glow on lit lamps, an outline. */
export class Effects {
  private composer: EffectComposer;
  private shading: N8AOPostPass;
  private bloom = new BloomEffect({luminanceThreshold: 1.6, luminanceSmoothing: 0.2, intensity: 0.7, radius: 0.6});
  private outline: OutlineEffect;

  constructor(renderer: THREE.WebGLRenderer, world: THREE.Scene, camera: THREE.Camera, outlineColor: string, private shafts: Shafts) {
    this.composer = new EffectComposer(renderer, {frameBufferType: THREE.HalfFloatType, multisampling: 4});
    this.shading = new N8AOPostPass(world, camera);
    // The radius is in pixels, so that a ball of 2 cm and a rail of 3 m are shaded alike.
    Object.assign(this.shading.configuration, {
      screenSpaceRadius: true, aoRadius: 28, distanceFalloff: 0.25, intensity: 2.2, aoSamples: 12, denoiseSamples: 8, halfRes: true,
      denoiseRadius: 8, color: new THREE.Color('#1b2733'),
    });
    this.outline = new OutlineEffect(world, camera, {
      blendFunction: BlendFunction.ALPHA, edgeStrength: 4, resolutionScale: 1, xRay: false,
      visibleEdgeColor: new THREE.Color(outlineColor).getHex(),
    });
    this.composer.addPass(new RenderPass(world, camera));
    this.composer.addPass(this.shading);
    this.composer.addPass(new EffectPass(
      camera, shafts, this.bloom, new ToneMappingEffect({mode: ToneMappingMode.NEUTRAL}), this.outline,
    ));
    this.composer.addPass(new EffectPass(camera, new SMAAEffect()));
  }

  use(look: Look) {
    this.shading.enabled = look.shading && !look.ink; // a drawing has lines, not soft shadows
    this.shafts.set('amount', look.shafts && !look.plain && !look.ink ? 1 : 0);
    this.bloom.blendMode.opacity.value = look.glow && !look.ink ? 1 : 0;
  }

  /** For slow computers. */
  simplify() {
    this.shading.configuration.aoSamples = 6;
    this.shafts.set('steps', 7);
  }

  select(things: THREE.Object3D[]) {
    this.outline.selection.set(things);
  }

  resize(width: number, height: number) {
    this.composer.setSize(width, height);
  }

  draw() {
    this.composer.render();
  }

  dispose() {
    this.composer.dispose();
  }
}
