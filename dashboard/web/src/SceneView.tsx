import {Button} from '@astryxdesign/core/Button';
import {ButtonGroup} from '@astryxdesign/core/ButtonGroup';
import {Text} from '@astryxdesign/core/Text';
import {ToggleButton} from '@astryxdesign/core/ToggleButton';
import {lazy, Suspense, useCallback, useEffect, useRef, useState} from 'react';
import {look} from './look';
import {movesInOnePlane, type Scene, type Simulation, type System} from './simulation';
import type {View} from './view3d';

const VIEWS = ['Front', 'Side', 'Top', 'Reset'];
const ZOOM = 1.25; // one press of a zoom button
const EDGE = 4; // px around the names in the view of the whole lab

// Three.js is most of the code of this page. It loads beside the rest instead of holding it up.
const drawing = import('./view3d');
drawing.catch(() => {}); // told to the user below
const LookPanel = lazy(() => import('./LookPanel'));

/** Put the names over their systems, inside the view and clear of each other. */
function placeTags(tags: Map<string, HTMLElement>, places: Map<string, [number, number]>, width: number) {
  const list = [...tags].flatMap(([id, tag]) => {
    const at = places.get(id);
    const {offsetWidth = 0, offsetHeight = 0} = (tag.firstElementChild as HTMLElement | null) ?? {};
    return at ? [{tag, x: at[0], y: at[1], half: offsetWidth / 2, tall: offsetHeight}] : [];
  });
  const done: typeof list = [];
  // The nearest system keeps its place; names further back move up until they are free.
  for (const one of list.sort((a, b) => b.y - a.y)) {
    one.x = Math.min(width - one.half - EDGE, Math.max(one.half + EDGE, one.x));
    for (const other of [...done].sort((a, b) => b.y - a.y)) {
      const isClear = Math.abs(one.x - other.x) > one.half + other.half + EDGE
        || Math.abs(one.y - other.y) > other.tall + EDGE;
      if (!isClear) one.y = other.y - other.tall - EDGE - 1;
    }
    done.push(one);
  }
  for (const {tag, x, y} of list) tag.style.translate = `${x.toFixed(1)}px ${y.toFixed(1)}px`;
}

/** The lab in 3D, with all systems in it. Drag a part of the chosen one to push it, drag the background to
 *  look around. It stays when another system is chosen: the camera goes there. */
export function SceneView({sim, scene, systems, onChoose, observing}: {
  observing: boolean; sim: Simulation; scene: Scene; systems: System[]; onChoose: (system: string) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<View | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading');
  const [isPlain, setPlain] = useState(look.plain);
  const [isApart, setApart] = useState(false);
  const [hasPanel, setPanel] = useState(false);
  const [isLab, setLab] = useState(false);
  const tags = useRef(new Map<string, HTMLElement>());
  const chosen = useRef(scene.id);
  const all = useRef(systems); // the lab is built once
  const choose = useRef(onChoose);
  useEffect(() => {
    choose.current = onChoose;
  });
  const showLook = useCallback(() => view.current?.showLook(), []);

  useEffect(() => {
    let isGone = false;
    drawing.then(({createView}) => {
      if (isGone) return;
      view.current = createView(host.current!, sim, all.current, chosen.current, look, {
        apart: setApart, lab: setLab, choose: id => (id === chosen.current ? view.current?.go(id) : choose.current(id)),
        // Moved with every picture, so React is not asked.
        tags: places => places && placeTags(tags.current, places, host.current!.clientWidth),
      });
      setState('ready');
    }).catch(error => {
      console.error(error);
      if (!isGone) setState('failed');
    });
    return () => {
      isGone = true;
      view.current?.close();
      view.current = null;
    };
  }, [sim]);

  useEffect(() => {
    chosen.current = scene.id;
    view.current?.go(scene.id);
  }, [scene.id]);

  useEffect(() => {
    if (!observing) return;
    const previous = look.plain;
    look.plain = true;
    setPlain(true);
    showLook();
    return () => {
      look.plain = previous;
      setPlain(previous);
      showLook();
    };
  }, [observing, showLook]);

  if (state === 'failed') {
    return (
      <div className="view view-failed">
        <Text>This browser could not start 3D graphics (WebGL). The plots and controls still work.</Text>
      </div>
    );
  }
  return (
    <>
      <div className="view" data-state={state} ref={host}>
        <div className="view-tools">
          <ButtonGroup label="Point of view" size="sm">
            {VIEWS.map(name => (
              <Button
                key={name} label={name} aria-label={name === 'Reset' ? 'Reset view' : `${name} view`}
                onClick={() => view.current?.look(name)}
              />
            ))}
          </ButtonGroup>
          <div>
            <ToggleButton
              size="sm" label="Whole lab" isPressed={isLab}
              onPressedChange={next => (next ? view.current?.showLab() : view.current?.go(scene.id))}
            />
          </div>
          <ButtonGroup label="Zoom" size="sm">
            <Button label="−" aria-label="Zoom out" onClick={() => view.current?.zoom(ZOOM)} />
            <Button label="+" aria-label="Zoom in" onClick={() => view.current?.zoom(1 / ZOOM)} />
          </ButtonGroup>
          <div>
            <ToggleButton
              size="sm" label="Take apart" isDisabled={observing} isPressed={isApart}
              onPressedChange={next => view.current?.takeApart(next)}
            />
          </div>
          <div>
            <ToggleButton
              size="sm"
              label="Plain view"
              isPressed={isPlain}
              onPressedChange={next => {
                look.plain = next;
                setPlain(next);
                showLook();
              }}
            />
          </div>
          <div>
            <ToggleButton size="sm" label="Look" isPressed={hasPanel} onPressedChange={setPanel} />
          </div>
        </div>
        <div className="tags" hidden={!isLab}>
          {systems.map(({id, name}) => (
            <div
              key={id} className="tag"
              ref={element => {
                if (element) tags.current.set(id, element);
                else tags.current.delete(id);
              }}>
              <Button size="sm" label={name} onClick={() => (id === scene.id ? view.current?.go(id) : onChoose(id))} />
            </div>
          ))}
        </div>
        {hasPanel ? <Suspense><LookPanel look={look} onChange={showLook} /></Suspense> : null}
      </div>
      <div className="view-hint">
        <Text type="supporting">
          {isLab ? 'Click a system to go to it.' : observing ? 'Drag the background to look around. Attempts reset automatically on failure or timeout.' : isApart ? 'Paused while apart. Press Play to put it together.' : (
            <>
              Drag a part to push it. Pause first to place it. Drag the background to look around.
              {!movesInOnePlane(scene) && <span className="needs-keys"> Hold Shift to drag it level.</span>}
            </>
          )}
        </Text>
      </div>
    </>
  );
}
