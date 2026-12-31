import type {Simulation} from './simulation';

const SEND_MS = 50; // the server lets go by itself after 500 ms without news
const DEAD = 0.12; // sticks never rest exactly at 0

/** What a gamepad says now. Right and forward run from -1 to 1. */
export type PadState = {name: string; right: number; forward: number; pressed: Set<number>};

/** Buttons of the standard layout that browsers use: Xbox names, PlayStation names in brackets. */
export const BUTTON = {play: 0, pause: 1, reset: 8, menu: 9}; // A (cross), B (circle), View (share), Menu (options)

/** Leave out the small wobble in the middle, and start from 0 at its edge. */
const settle = (value = 0) => (Math.abs(value) < DEAD ? 0 : (value - Math.sign(value) * DEAD) / (1 - DEAD));

/** The first gamepad that the browser knows. It only tells about one after a button on it was pressed. */
export function readPad(isVehicle: boolean): PadState | null {
  const pad = navigator.getGamepads?.().find(p => p?.connected && p.axes.length >= 2);
  if (!pad) return null;
  const [leftX, leftY, rightX] = pad.axes.map(settle);
  // A vehicle also turns with the right stick, as in most games.
  const right = isVehicle && Math.abs(rightX ?? 0) > Math.abs(leftX) ? rightX : leftX;
  return {
    name: pad.id.replace(/\s*\((?:[^()]|\([^()]*\))*\)\s*$/, '') || 'Gamepad', right, forward: -leftY,
    pressed: new Set(pad.buttons.flatMap((b, i) => (b.pressed ? [i] : []))),
  };
}

/** Sends the stick to the server while it is held, and once more when it is let go. */
export class Stick {
  private last = 0;
  private isHeld = false;

  constructor(private sim: Simulation, private isVehicle: boolean) {}

  move(right: number, forward: number) {
    const isHeld = right !== 0 || forward !== 0;
    const now = performance.now();
    if (!isHeld && !this.isHeld) return;
    if (isHeld && now - this.last < SEND_MS) return;
    this.last = now;
    this.isHeld = isHeld;
    if (!this.isVehicle) {
      // It rolls any way at once, so forward is away from the viewer, wherever the camera stands.
      const {heading} = this.sim;
      [right, forward] = [
        -Math.sin(heading) * right - Math.cos(heading) * forward, Math.cos(heading) * right - Math.sin(heading) * forward,
      ];
    }
    this.sim.send({type: 'steer', right, forward});
  }
}
