/** How the 3D view is drawn. None of it changes the simulation. */
export type Look = {
  plain: boolean; ink: boolean;
  light: number; from: number; // brightness, and the direction of the lamp in degrees
  shading: boolean; glow: boolean; rim: boolean; reflection: boolean;
  shafts: boolean; // light from the windows in the dusty air
  path: boolean; dust: boolean;
};

export const DEFAULTS: Look = {
  plain: false, ink: false, light: 1, from: 0, shading: true, glow: true, rim: true, reflection: true,
  shafts: true, path: true, dust: true,
};

/** Kept while the page is open, so that every system is drawn the same way. */
export const look: Look = {...DEFAULTS};
