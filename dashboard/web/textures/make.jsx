// Surface textures for the 3D models, made with EffectCraft's Fractal Noise.
// Each one is a grey image: the page uses it for roughness, for bumps, or as wood grain.
//   effectcraft-cli script make.jsx --empty --save-as textures.ecproj
//   effectcraft-cli render-frame --project textures.ecproj --comp brushed --out brushed.png
function texture(name, wide, high, contrast, detail, seed) {
  var comp = app.project.items.addComp(name, 512, 512, 1, 1, 30);
  var layer = comp.layers.addSolid([0.5, 0.5, 0.5], name, 512, 512, 1);
  var noise = layer.property("ADBE Effect Parade").addProperty("ADBE Fractal Noise");
  noise.property("Contrast").setValue(contrast);
  noise.property("Complexity").setValue(detail);
  noise.property("Evolution").setValue(seed);
  var transform = noise.property("Transform");
  transform.property("Uniform Scaling").setValue(0);
  transform.property("Scale Width").setValue(wide);
  transform.property("Scale Height").setValue(high);
}
texture("brushed", 900, 2, 70, 4, 40); // machined metal: fine lines along x
texture("wood", 700, 14, 90, 6, 110); // long grain along x
texture("grain", 5, 5, 60, 3, 200); // moulded plastic, rubber and plaster
