import {useEffect, useState} from 'react';

export type Control = {
  id: string; label: string; min: number; max: number; step: number; default: number; unit: string;
};
export type Vector = [number, number, number];
export type Drive = Control & {
  body: string; axis: Vector; negative: string; positive: string; keys: [string, string];
};
export type Reading = {
  id: string; label: string; min: number; max: number; decimals: number; unit: string; geom: string;
};
export type Controller = {id: string; name: string; note: string; settings: Control[]};
/** Physical settings that belong together, such as one kind of ball. */
export type Preset = {name: string; values: Record<string, number>};
/** Weights that nobody has measured, in kg. */
export type Guess = {part: string; low: number; middle: number; high: number; count: number};
export type Task = {id: string; name: string; note: string};
export type Scene = {
  id: string; environment: 'bench' | 'floor';
  /** Whether the camera keeps up with frame.centre. */
  follow: boolean;
  view: {centre: Vector; width: number; height: number};
  drives: Drive[]; goals: Control[]; controllers: Controller[]; start: Control[]; sensors: Control[];
  /** How a stick drives it: like a car, or any way over the floor. Null when it cannot be driven. */
  steering: 'vehicle' | 'floor' | null;
  presets: Preset[]; presetsName: string; canNavigate: boolean; guesses: Guess[];
  hasFilter: boolean; params: Control[]; readings: Reading[]; tasks: Task[]; speeds: number[];
  /** Which of frame.geoms can be dragged. */
  grabbable: number[];
};
export type Geom = {
  name: string; shape: string; size: Vector; rgba: [number, number, number, number]; pos: Vector;
  quat: [number, number, number, number];
};
export type Point = [number, number];
export type Frame = {
  navigation?: {scenario: 'static' | 'crossing' | 'sudden'; triggered: boolean; goal: Point; posts: Point[]; radius: number; origin: Point; points: Point[];
    nearest: number; reach: number; distance: number; status: string};
  attempt?: {episode: number; failures: number; best: number; failed: boolean; timeout: boolean};
  time: number; running: boolean; readings: Record<string, number>; height: number;
  drives: Record<string, number>; anchors: Record<string, {pos: Vector; axis: Vector}>;
  centre: Vector; grab: {from: Vector; to: Vector} | null; mode: string; geoms: Geom[];
};
export type Training = {
  mode: 'live' | 'preview' | 'fast';
  state: 'idle' | 'running' | 'done' | 'stopped' | 'error';
  system: string | null; task: string | null; elapsed: number; minutes: number; steps: number;
  scores: number[]; survived: number; message: string;
};
export type Policy = {survived: number; reward: number; steps: number};
/** The saved policy of each task, or null for a task that has none. */
export type Policies = Record<string, Policy | null>;
/** A system, with what it looks like before anyone touched it. */
export type System = {id: string; name: string; ready: boolean; scene?: Scene; frame?: Frame};
type Sample = {time: number; readings: Record<string, number>};
export type State = {
  status: 'connecting' | 'open' | 'closed';
  systems: System[]; scene: Scene | null; running: boolean; error: string;
  training: Training | null; policies: Policies;
};

export const watching = ({training, scene}: State) =>
  training?.state === 'running' && training.system === scene?.id && training.mode !== 'fast';

/** The carts on a rail only move left, right, up and down as seen from the front. */
export const movesInOnePlane = (scene: Scene) => scene.environment === 'bench' && scene.id !== 'ball-and-plate';

/** Seconds of simulated time the plots show. */
export const WINDOW = 10;
const RETRY_MS = 1500;

/** The connection to server.py. Frames arrive up to 60 times a second, so they go
 *  straight to the views that draw them; React only hears about slower changes. */
export class Simulation {
  frame: Frame | null = null;
  history: Sample[] = [];
  /** Where the pointer is across the plots, from 0 to 1, or null. */
  hover: number | null = null;
  /** The direction from the system to the camera, in rad, for a stick that steers as seen on the screen. */
  heading = -Math.PI / 2;
  state: State = {
    status: 'connecting', systems: [], scene: null, running: false, error: '', training: null, policies: {},
  };
  private socket: WebSocket | null = null;
  private retry = 0;
  private drawing = 0;
  private wanted: string | null = null;
  private isOpening = false; // frames that arrive now are still of the system before
  private views = new Set<() => void>();
  private watchers = new Set<() => void>();

  start = () => {
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
    const socket = new WebSocket(`${scheme}://${location.host}/ws`);
    this.socket = socket;
    socket.onmessage = event => this.receive(JSON.parse(event.data));
    socket.onclose = () => {
      if (this.socket !== socket) return;
      this.update({status: 'closed', running: false});
      this.retry = window.setTimeout(this.start, RETRY_MS);
    };
    return this.stop;
  };

  stop = () => {
    clearTimeout(this.retry);
    const socket = this.socket;
    this.socket = null;
    socket?.close();
  };

  /** Choose a system, or null for one that is not built. */
  open(system: string | null) {
    this.wanted = system;
    this.frame = null;
    this.history = [];
    // The server told about every system at the start, so there is nothing to wait for.
    const scene = this.state.systems.find(s => s.id === system)?.scene ?? null;
    this.isOpening = true;
    this.update({scene, running: false, error: '', training: null, policies: {}});
    if (system) this.send({type: 'open', system});
  }

  send(message: object) {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message));
  }

  setHover(hover: number | null) {
    this.hover = hover;
    this.redraw();
  }

  /** Call `view` whenever there is something new to draw. */
  onFrame(view: () => void) {
    this.views.add(view);
    return () => void this.views.delete(view);
  }

  onState(watcher: () => void) {
    this.watchers.add(watcher);
    return () => void this.watchers.delete(watcher);
  }

  private receive(message: {type: string} & Record<string, unknown>) {
    if (message.type === 'systems') {
      this.update({status: 'open', systems: message.systems as System[]});
      if (this.wanted) this.open(this.wanted);
    } else if (message.type === 'scene') {
      this.isOpening = message.id !== this.wanted; // the answer to an earlier choice changes nothing
    } else if (message.type === 'training') {
      this.update({training: message as unknown as Training});
    } else if (message.type === 'policies') {
      this.update({policies: message.saved as Policies});
    } else if (message.type === 'error') {
      this.update({error: message.message as string});
    } else if (message.type === 'frame') {
      // The server sends the next frame only after this, so none can queue up.
      this.send({type: 'seen'});
      if (this.state.scene && !this.isOpening) this.addFrame(message as unknown as Frame);
    }
  }

  private addFrame(frame: Frame) {
    if (frame.attempt?.episode !== this.frame?.attempt?.episode || (frame.attempt && frame.mode !== this.frame?.mode)) this.history = [];
    const last = this.history.at(-1);
    if (last && frame.time < last.time) this.history = [];
    if (last && frame.time === last.time) this.history.pop();
    this.history.push({time: frame.time, readings: frame.readings});
    const oldest = this.history.findIndex(s => s.time >= frame.time - WINDOW - 0.1);
    if (oldest > 0) this.history.splice(0, oldest);
    this.frame = frame;
    if (frame.running !== this.state.running) this.update({running: frame.running, error: ''});
    this.redraw();
  }

  /** Draw the newest state once per screen refresh, however often it changes. */
  private redraw() {
    this.drawing ||= requestAnimationFrame(() => {
      this.drawing = 0;
      this.views.forEach(view => view());
    });
  }

  private update(change: Partial<State>) {
    this.state = {...this.state, ...change};
    this.watchers.forEach(watcher => watcher());
  }
}

/** CSS variables for the arrows and plots of the drives, in order. */
const DRIVE_COLOURS = ['--part-drive', '--part-drive-2', '--part-drive-3'];
export const driveColour = (index: number) => DRIVE_COLOURS[index % DRIVE_COLOURS.length];

export function useSimulation() {
  const [sim] = useState(() => new Simulation());
  const [state, setState] = useState(sim.state);
  useEffect(() => {
    const unwatch = sim.onState(() => setState(sim.state));
    const stop = sim.start();
    return () => {
      unwatch();
      stop();
    };
  }, [sim]);
  return {sim, state};
}
