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
import {type Scene, type Simulation, useSimulation} from './simulation';
import {Trace} from './Trace';

const START_COMMAND = String.raw`.venv\Scripts\python dashboard\server.py`;
const systemInUrl = () => new URLSearchParams(location.search).get('system');

function RunControls({sim, scene, running, isDisabled}: {
  sim: Simulation; scene: Scene; running: boolean; isDisabled: boolean;
}) {
  const [speed, setSpeed] = useState(1);
  const clock = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const tick = () => {
      if (clock.current) clock.current.textContent = `${(sim.frame?.time ?? 0).toFixed(2)} s`;
    };
    tick();
    return sim.onFrame(tick);
  }, [sim]);

  return (
    <div className="run">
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
      <div className="clock">
        <Text type="large" hasTabularNumbers>
          <span className="visually-hidden">Simulated time </span>
          <span ref={clock} />
        </Text>
      </div>
    </div>
  );
}

function Workspace({sim, scene, running, isDisabled}: {
  sim: Simulation; scene: Scene; running: boolean; isDisabled: boolean;
}) {
  return (
    <div className="workspace">
      <section className="stage" aria-label="Simulation">
        <SceneView sim={sim} scene={scene} />
        <RunControls sim={sim} scene={scene} running={running} isDisabled={isDisabled} />
      </section>
      <section className="traces" aria-label="Measurements">
        {scene.readings.map((reading, i) => (
          <Trace key={reading.id} sim={sim} reading={reading} hasAxis={i === scene.readings.length - 1} />
        ))}
      </section>
      <section className="controls" aria-label="Controls">
        <Controls sim={sim} scene={scene} isDisabled={isDisabled} />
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
  const {sim, status, systems, scene, running, error} = useSimulation();
  const [chosen, setChosen] = useState(systemInUrl);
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
        ) : error ? (
          <Banner status="warning" container="section" title={error} />
        ) : undefined
      }>
      <h1 className="visually-hidden">{name ?? 'Balancing systems'}</h1>
      {system && !system.ready ? (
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
        <Workspace key={id} sim={sim} scene={scene} running={running} isDisabled={isClosed} />
      ) : (
        <Loading />
      )}
    </AppShell>
  );
}
