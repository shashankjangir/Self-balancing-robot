import {useEffect, useRef} from 'react';
import {Pane} from 'tweakpane';
import {DEFAULTS, type Look} from './look';

/** Settings for the drawing only, made with Tweakpane. Loaded when it is first opened. */
export default function LookPanel({look, onChange}: {look: Look; onChange: () => void}) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const pane = new Pane({container: host.current!});
    pane.addBinding(look, 'ink', {label: 'Ink drawing'});
    pane.addBinding(look, 'light', {label: 'Brightness', min: 0.5, max: 1.6, step: 0.05});
    pane.addBinding(look, 'from', {label: 'Light from', min: -180, max: 180, step: 5, format: v => `${v.toFixed(0)}°`});
    pane.addBinding(look, 'shading', {label: 'Soft shading'});
    pane.addBinding(look, 'glow', {label: 'Lamp glow'});
    pane.addBinding(look, 'rim', {label: 'Bright edges'});
    pane.addBinding(look, 'reflection', {label: 'Reflection'});
    pane.addBinding(look, 'shafts', {label: 'Light shafts'});
    pane.addBinding(look, 'path', {label: 'Path'});
    pane.addBinding(look, 'dust', {label: 'Dust on impact'});
    pane.on('change', onChange);
    pane.addButton({title: 'Restore'}).on('click', () => {
      Object.assign(look, DEFAULTS, {plain: look.plain}); // plain has its own button
      pane.refresh();
      onChange();
    });
    return () => pane.dispose();
  }, [look, onChange]);

  return <div className="look-panel" ref={host} role="group" aria-label="Look of the 3D view" />;
}
