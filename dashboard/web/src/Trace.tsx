import {Text} from '@astryxdesign/core/Text';
import {type PointerEvent, useEffect, useRef} from 'react';
import {driveColour, type Frame, type Reading, type Scene, type Simulation, WINDOW} from './simulation';

const TICK = 2; // seconds between time labels

function format(value: number, {decimals, unit}: Reading) {
  const text = value.toFixed(decimals).replace(/^-(0(?:\.0+)?)$/, '$1').replace('-', '−');
  return unit === '°' ? text + unit : `${text} ${unit}`;
}

/** The colour of the part or the drive that a reading is about. */
function colourOf(reading: Reading, scene: Scene, frame: Frame | null, token: (name: string) => string) {
  const part = frame?.geoms.find(g => g.name === reading.geom && reading.geom);
  if (part) {
    const [r, g, b] = part.rgba;
    // A pale part would vanish on the white page, so its line is a darker shade of the same hue.
    const shade = Math.min(1, 0.55 / (0.3 * r + 0.59 * g + 0.11 * b));
    return `rgb(${[r, g, b].map(c => Math.round(c * shade * 255)).join(' ')})`;
  }
  const drive = scene.drives.findIndex(d => d.id === reading.id || d.label === reading.label);
  return token(drive < 0 ? '--trace-ink' : driveColour(drive));
}

/** One measurement over the last few seconds, in the colour of the part it measures. */
export function Trace({sim, scene, reading, hasAxis}: {
  sim: Simulation; scene: Scene; reading: Reading; hasAxis: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const value = useRef<HTMLSpanElement>(null);
  const swatch = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const element = canvas.current!;
    const context = element.getContext('2d')!;
    const style = getComputedStyle(element);
    const token = (name: string) => style.getPropertyValue(name).trim();
    const grid = token('--trace-grid');
    const ink = token('--trace-ink');
    const font = `12px ${style.fontFamily}`;

    const levels = [...new Set([reading.max, 0, reading.min])].filter(
      v => v >= reading.min && v <= reading.max,
    );

    const draw = () => {
      if (!swatch.current || !value.current) return; // the page has just closed this plot
      const width = element.clientWidth;
      const height = element.clientHeight;
      const ratio = devicePixelRatio;
      if (element.width !== Math.round(width * ratio) || element.height !== Math.round(height * ratio)) {
        element.width = Math.round(width * ratio);
        element.height = Math.round(height * ratio);
      }
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, width, height);

      const now = sim.frame?.time ?? 0;
      const from = Math.max(0, now - WINDOW);
      const left = 44;
      const bottom = height - (hasAxis ? 22 : 6);
      const xOf = (time: number) => left + ((time - from) / WINDOW) * (width - left - 2);
      const yOf = (v: number) =>
        bottom - ((v - reading.min) / (reading.max - reading.min)) * (bottom - 6);

      context.font = font;
      context.lineWidth = 1;
      context.strokeStyle = grid;
      context.fillStyle = ink;
      context.textAlign = 'right';
      context.textBaseline = 'middle';
      for (const level of levels) {
        const y = Math.round(yOf(level)) + 0.5;
        context.beginPath();
        context.moveTo(left, y);
        context.lineTo(width, y);
        context.stroke();
        context.fillText(String(level).replace('-', '−'), left - 8, y);
      }
      if (hasAxis) {
        context.textBaseline = 'alphabetic';
        for (let t = Math.ceil(from / TICK) * TICK; t <= from + WINDOW; t += TICK) {
          const x = xOf(t);
          context.textAlign = x < left + 12 ? 'left' : x > width - 16 ? 'right' : 'center';
          context.fillText(`${t} s`, x, height - 4);
        }
      }

      const colour = colourOf(reading, scene, sim.frame, token);
      swatch.current.style.background = colour;
      context.strokeStyle = colour;
      context.lineWidth = 2;
      context.lineJoin = 'round';
      context.beginPath();
      let previous: number | null = null;
      for (const {time, readings} of sim.history) {
        if (time < from) continue;
        const v = readings[reading.id];
        // An angle passing from +180 to -180 is not a jump, so do not join it up.
        const wrapped = previous !== null && Math.abs(v - previous) > (reading.max - reading.min) / 2;
        if (previous === null || (wrapped && reading.unit === '°')) context.moveTo(xOf(time), yOf(v));
        else context.lineTo(xOf(time), yOf(v));
        previous = v;
      }
      context.stroke();

      let shown = sim.history.at(-1);
      if (sim.hover !== null && sim.history.length) {
        const time = from + ((sim.hover * width - left) / (width - left - 2)) * WINDOW;
        shown = sim.history.reduce((a, b) => (Math.abs(b.time - time) < Math.abs(a.time - time) ? b : a));
        context.strokeStyle = ink;
        context.lineWidth = 1;
        context.beginPath();
        context.moveTo(xOf(shown.time), 4);
        context.lineTo(xOf(shown.time), bottom);
        context.stroke();
      }
      if (shown) {
        context.fillStyle = colour;
        context.beginPath();
        context.arc(xOf(shown.time), yOf(shown.readings[reading.id]), 4, 0, 2 * Math.PI);
        context.fill();
        const at = sim.hover === null ? '' : ` at ${shown.time.toFixed(2)} s`;
        value.current.textContent = format(shown.readings[reading.id], reading) + at;
      }
    };
    draw();
    void document.fonts.ready.then(draw);
    const unsubscribe = sim.onFrame(draw);
    const sizer = new ResizeObserver(draw);
    sizer.observe(element);
    return () => {
      unsubscribe();
      sizer.disconnect();
    };
  }, [sim, scene, reading, hasAxis]);

  const point = (event: PointerEvent) => {
    const box = event.currentTarget.getBoundingClientRect();
    sim.setHover((event.clientX - box.left) / box.width);
  };

  return (
    <div className="trace">
      <div className="trace-head">
        <span className="swatch" ref={swatch} aria-hidden="true" />
        <Text type="label">{reading.label}</Text>
        <Text type="label" hasTabularNumbers>
          <span ref={value} />
        </Text>
      </div>
      <canvas
        ref={canvas}
        className={hasAxis ? 'trace-plot has-axis' : 'trace-plot'}
        role="img"
        aria-label={`Plot of ${reading.label.toLowerCase()} over the last ${WINDOW} seconds`}
        onPointerMove={point}
        onPointerLeave={() => sim.setHover(null)}
      />
    </div>
  );
}
