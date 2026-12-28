import {useEffect, useState} from 'react';

export type Control = {
  id: string; label: string; min: number; max: number; step: number; default: number; unit: string;
};
export type Drive = Control & {axis: [number, number, number]; negative: string; positive: string};
export type Reading = {
  id: string; label: string; min: number; max: number; decimals: number; unit: string; geom: string;
};
export type Controller = {id: string; name: string; gains: Control[]};
export type Scene = {
  view: {centre: [number, number, number]; width: number};
  drive: Drive; controllers: Controller[]; start: Control[]; params: Control[]; readings: Reading[]; speeds: number[];
};
export type Geom = {
  name: string; shape: string; size: [number, number, number];
  rgba: [number, number, number, number]; pos: [number, number, number];
  quat: [number, number, number, number];
};
export type Frame = {
  time: number; running: boolean; readings: Record<string, number>; height: number;
  anchor: [number, number, number]; geoms: Geom[];
};
export type System = {id: string; name: string; ready: boolean};
type Sample = {time: number; readings: Record<string, number>};
type State = {
  status: 'connecting' | 'open' | 'closed';
  systems: System[]; scene: Scene | null; running: boolean; error: string;
};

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
  state: State = {status: 'connecting', systems: [], scene: null, running: false, error: ''};
  private socket: WebSocket | null = null;
  private retry = 0;
  private drawing = 0;
  private wanted: string | null = null;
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
    this.update({scene: null, running: false, error: ''});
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
      this.update({scene: message as unknown as Scene});
    } else if (message.type === 'error') {
      this.update({error: message.message as string});
    } else if (message.type === 'frame') {
      // The server sends the next frame only after this, so none can queue up.
      this.send({type: 'seen'});
      if (this.state.scene) this.addFrame(message as unknown as Frame);
    }
  }

  private addFrame(frame: Frame) {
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
  return {sim, ...state};
}
