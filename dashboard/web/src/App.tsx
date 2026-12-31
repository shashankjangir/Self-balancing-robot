import {AppShell} from '@astryxdesign/core/AppShell';
import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {Skeleton} from '@astryxdesign/core/Skeleton';
import {Tab, TabList} from '@astryxdesign/core/TabList';
import {Text} from '@astryxdesign/core/Text';
import {TopNav, TopNavHeading} from '@astryxdesign/core/TopNav';
import {useEffect, useRef, useState} from 'react';
import {Controls} from './Controls';
import {SceneView} from './SceneView';
import {type Scene, type Simulation, type State, useSimulation, watching} from './simulation';
import {Trace} from './Trace';
import {SilyGuesses, SilyParts} from './SilyParts';

const START_COMMAND = String.raw`.venv\Scripts\python dashboard\server.py`;
const systemInUrl = () => new URLSearchParams(location.search).get('system');
const SILY_VIEWS = {simulation: 'Simulation', guesses: 'Guessed weights', parts: 'Parts register'};
type SilyView = keyof typeof SILY_VIEWS;

function RunControls({sim, scene, running, isDisabled, observing}: {
  sim: Simulation; scene: Scene; running: boolean; isDisabled: boolean; observing: boolean;
}) {
  const [speed, setSpeed] = useState(1);
  const clock = useRef<HTMLSpanElement>(null);
  const mode = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const tick = () => {
      if (clock.current) clock.current.textContent = `${(sim.frame?.time ?? 0).toFixed(2)} s`;
      const attempt = sim.frame?.attempt;
      const source = sim.frame?.mode === 'live' ? 'Live training' : 'Preview';
      const doing = attempt
        ? sim.frame?.navigation ? `${source} · Try ${attempt.episode} · ${sim.frame.navigation.scenario} · ${sim.frame.navigation.status} · ${sim.frame.navigation.distance.toFixed(2)} m left`
        : `${source} · Try ${attempt.episode} · ${attempt.failures} failed · Best completed ${attempt.best.toFixed(2)} s`
        : sim.frame?.mode ?? '';
      // Only when it changes, or a screen reader would repeat it.
      if (mode.current && mode.current.textContent !== doing) mode.current.textContent = doing;
    };
    tick();
    return sim.onFrame(tick);
  }, [sim]);

  return (
    <div className="run">
      {observing ? (
        <Button label="Stop training" isDisabled={isDisabled} onClick={() => sim.send({type: 'stop-training'})} />
      ) : <>
          <Button
            variant="primary"
            label={running ? 'Pause' : 'Play'}
            width={80}
            isDisabled={isDisabled}
            onClick={() => sim.send({type: 'run', running: !running})}
          />
          <Button label="Step 0.01 s" isDisabled={isDisabled} onClick={() => sim.send({type: 'step'})} />
          <Button label="Reset" isDisabled={isDisabled} onClick={() => sim.send({type: 'reset'})} />
          <SegmentedControl
            label="Simulation speed"
            value={String(speed)}
            isDisabled={isDisabled}
            onChange={value => {
              setSpeed(Number(value));
              sim.send({type: 'speed', value: Number(value)});
            }}>
            {scene.speeds.map(s => (
              <SegmentedControlItem key={s} value={String(s)} label={`${s}×`} />
            ))}
          </SegmentedControl>
      </>}
      <div className="clock">
        <Text type="supporting"><span ref={mode} role="status" /></Text>
        <Text type="large" hasTabularNumbers>
          <span className="visually-hidden">Simulated time </span>
          <span ref={clock} />
        </Text>
      </div>
    </div>
  );
}

function Workspace({sim, scene, state, isDisabled, onChoose}: {
  sim: Simulation; scene: Scene; state: State; isDisabled: boolean; onChoose: (system: string) => void;
}) {
  // Many plots go side by side, so that the 3D view keeps its height.
  const observing = watching(state);
  const stage = useRef<HTMLElement>(null);
  useEffect(() => {
    if (observing) stage.current?.scrollIntoView({block: 'nearest'});
  }, [observing]);
  const columns = scene.readings.length > 3 ? 2 : 1;
  return (
    <div className="workspace">
      <section ref={stage} className="stage" aria-label="Simulation">
        <SceneView observing={observing} sim={sim} scene={scene} systems={state.systems} onChoose={onChoose} />
        <RunControls key={scene.id} sim={sim} scene={scene} running={state.running} isDisabled={isDisabled} observing={observing} />
      </section>
      <section className={columns > 1 ? 'traces is-paired' : 'traces'} aria-label="Measurements">
        {scene.readings.map((reading, i) => (
          <Trace
            key={`${scene.id} ${reading.id}`} sim={sim} scene={scene} reading={reading}
            hasAxis={i >= scene.readings.length - columns}
          />
        ))}
      </section>
      <section className="controls" aria-label="Controls">
        <Controls key={scene.id} sim={sim} scene={scene} state={state} isDisabled={isDisabled} />
      </section>
    </div>
  );
}

function Loading() {
  return (
    <div className="workspace" aria-busy="true" aria-label="Loading the simulation">
      <div className="stage"><Skeleton /></div>
      <div className="traces"><Skeleton height={240} /></div>
      <div className="controls"><Skeleton /></div>
    </div>
  );
}

export function App() {
  const {sim, state} = useSimulation();
  const {status, systems, scene, error} = state;
  const [chosen, setChosen] = useState(systemInUrl);
  const [silyView, setSilyView] = useState<SilyView>('simulation');
  const system = systems.find(s => s.id === chosen) ?? systems[0];
  const firstReady = systems.find(s => s.ready);

  useEffect(() => {
    const follow = () => setChosen(systemInUrl());
    addEventListener('popstate', follow);
    return () => removeEventListener('popstate', follow);
  }, []);

  const id = system?.id;
  const ready = system?.ready;
  const name = system?.name;
  useEffect(() => {
    if (!id) return;
    document.title = `${name} | Balancing systems`;
    sim.open(ready ? id : null);
  }, [sim, id, ready, name]);

  const choose = (next: string) => {
    if (next === id) return;
    history.pushState(null, '', `?system=${next}`);
    setChosen(next);
  };

  const isClosed = status === 'closed';
  const isOld = systems.some(s => s.ready && !s.scene); // it was started before the systems shared a lab
  const silyBar = id === 'sily' && (
    <div className="sily-bar">
      <SegmentedControl label="SILy" value={silyView} onChange={value => setSilyView(value as SilyView)}>
        {Object.entries(SILY_VIEWS).map(([value, label]) => (
          <SegmentedControlItem key={value} value={value} label={label} />
        ))}
      </SegmentedControl>
      {silyView !== 'parts' && (
        <p><strong>Rough model.</strong> Every weight, size and motor figure is a guess. Nothing has been chosen or weighed.</p>
      )}
    </div>
  );
  return (
    <AppShell
      variant="wash"
      topNav={
        <TopNav
          heading={<TopNavHeading heading="Balancing systems" />}
          startContent={
            <TabList value={id ?? ''} onChange={choose}>
              {systems.map(s => <Tab key={s.id} value={s.id} label={s.name} />)}
            </TabList>
          }
        />
      }
      banner={
        isClosed ? (
          <Banner
            status="error"
            container="section"
            title="The simulation server is not running"
            description={`Start it from the project folder with ${START_COMMAND}. This page reconnects by itself.`}
          />
        ) : isOld ? (
          <Banner
            status="warning"
            container="section"
            title="The simulation server is older than this page"
            description={`Stop it with Ctrl+C, then start it again with ${START_COMMAND}.`}
          />
        ) : error ? (
          <Banner status="warning" container="section" title={error} />
        ) : undefined
      }>
      <h1 className="visually-hidden">{name ?? 'Balancing systems'}</h1>
      <div className={silyBar ? 'page has-bar' : 'page'}>
      {silyBar}
      {id === 'sily' && silyView === 'parts' ? <SilyParts />
        : id === 'sily' && silyView === 'guesses' && scene ? <SilyGuesses guesses={scene.guesses} />
        : system && !system.ready ? (
        <div className="empty">
          <EmptyState
            headingLevel={2}
            title={`${system.name} is not built yet`}
            description="Its simulation and controls will appear here when we reach it in the plan."
            actions={
              firstReady && (
                <Button label={`Open ${firstReady.name.toLowerCase()}`} onClick={() => choose(firstReady.id)} />
              )
            }
          />
        </div>
      ) : scene ? (
        <Workspace sim={sim} scene={scene} state={state} isDisabled={isClosed} onChoose={choose} />
      ) : (
        <Loading />
      )}
      </div>
    </AppShell>
  );
}
