import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {HStack} from '@astryxdesign/core/HStack';
import {RadioList, RadioListItem} from '@astryxdesign/core/RadioList';
import {Switch} from '@astryxdesign/core/Switch';
import {Tab, TabList} from '@astryxdesign/core/TabList';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/VStack';
import {type ReactNode, useState} from 'react';
import {Course} from './Course';
import {ControlSlider} from './ControlSlider';
import {Drives} from './Drives';
import type {Control, Policies, Preset, Scene, Simulation, State} from './simulation';
import {SteerPanel} from './SteerPanel';
import {watching} from './simulation';
import {TrainingPanel} from './TrainingPanel';

const defaults = (controls: Control[]) =>
  Object.fromEntries(controls.map(c => [c.id, c.default]));

function Group({title, note, sim, kind, controls, isDisabled, presets = [], presetsName = ''}: {
  title: string; note: string; sim: Simulation; kind: 'start' | 'param' | 'setting' | 'sensor' | 'goal';
  controls: Control[]; isDisabled: boolean; presets?: Preset[]; presetsName?: string;
}) {
  const [values, setValues] = useState(() => defaults(controls));
  const set = (id: string, value: number) => {
    setValues(old => ({...old, [id]: value}));
    sim.send({type: kind, id, value});
  };
  const preset = presets.find(p => Object.entries(p.values).every(([id, value]) => values[id] === value));
  const isDefault = controls.every(c => values[c.id] === c.default);
  return (
    <VStack gap={3}>
      <HStack hAlign="between" vAlign="center">
        <Heading level={2}>{title}</Heading>
        <Button
          size="sm"
          variant="ghost"
          label="Restore"
          aria-label={`Restore ${title.toLowerCase()} defaults`}
          isDisabled={isDisabled || isDefault}
          onClick={() => controls.forEach(c => values[c.id] !== c.default && set(c.id, c.default))}
        />
      </HStack>
      <Text type="supporting">{note}</Text>
      {presets.length > 0 && (
        <RadioList
          label={presetsName} value={preset?.name ?? ''} isDisabled={isDisabled}
          onChange={name => {
            const next = presets.find(p => p.name === name);
            Object.entries(next?.values ?? {}).forEach(([id, value]) => set(id, value));
          }}>
          {presets.map(p => <RadioListItem key={p.name} value={p.name} label={p.name} />)}
        </RadioList>
      )}
      {controls.map(control => (
        <ControlSlider
          key={control.id}
          control={control}
          value={values[control.id]}
          isDisabled={isDisabled}
          onChange={value => set(control.id, value)}
        />
      ))}
    </VStack>
  );
}

const BY_HAND = 'by-hand';
const LEARNED = 'learned-';

/** Who drives: the user alone, or a controller with the user pushing against it. */
function ControllerPanel({sim, scene, policies, chosen, onChoose, isDisabled}: {
  sim: Simulation; scene: Scene; policies: Policies; chosen: string; onChoose: (id: string) => void;
  isDisabled: boolean;
}) {
  const controller = scene.controllers.find(c => c.id === chosen);
  const isUntrained = (id: string) => id.startsWith(LEARNED) && !policies[id.slice(LEARNED.length)];
  return (
    <VStack gap={3}>
      <Heading level={2}>Who controls it</Heading>
      <RadioList
        label="Who controls the system" isLabelHidden value={chosen} isDisabled={isDisabled}
        onChange={onChoose}>
        <RadioListItem value={BY_HAND} label="By hand" />
        {scene.controllers.map(c => (
          <RadioListItem
            key={c.id} value={c.id} label={c.name} isDisabled={isUntrained(c.id)}
            description={isUntrained(c.id) ? 'not trained yet' : undefined}
          />
        ))}
      </RadioList>
      <Text type="supporting">
        {controller ? `${controller.note} Your pushes disturb it.` : 'Only your pushes act on the system.'}
      </Text>
      {controller && controller.settings.length > 0 && (
        <Group
          key={controller.id} title="Settings" kind="setting"
          note="These change the controller straight away."
          sim={sim} controls={controller.settings} isDisabled={isDisabled}
        />
      )}
    </VStack>
  );
}

function FilterSwitch({sim, isDisabled}: {sim: Simulation; isDisabled: boolean}) {
  const [isOn, setOn] = useState(true);
  return (
    <Switch
      label="Use the Kalman filter"
      description="Off: the controller works out the speeds from the raw measurements."
      value={isOn}
      isDisabled={isDisabled}
      onChange={on => {
        setOn(on);
        sim.send({type: 'filter', on});
      }}
    />
  );
}

export function Controls({sim, scene, state, isDisabled}: {
  sim: Simulation; scene: Scene; state: State; isDisabled: boolean;
}) {
  const [tab, setTab] = useState('control');
  const [chosen, setChosen] = useState(BY_HAND);
  const choose = (id: string) => {
    setChosen(id);
    sim.send({type: 'controller', id: id === BY_HAND ? null : id});
  };
  const navigating = chosen === 'navigate' || chosen === 'learned-navigate';
  const disconnected = isDisabled;
  isDisabled ||= watching(state);
  const common = {sim, scene, isDisabled};

  const tabs: {id: string; name: string; content: ReactNode}[] = [
    {
      id: 'control', name: 'Control', content: (
        <>
          {scene.steering && scene.canNavigate && (
            <Course sim={sim} isDisabled={isDisabled} active={navigating} trained={Boolean(state.policies.navigate)} vehicle={scene.steering === 'vehicle'}
              start={() => {
                choose(state.policies.navigate ? 'learned-navigate' : 'navigate');
                sim.send({type: 'reset'});
                sim.send({type: 'run', running: true});
              }} />
          )}
          {scene.steering && !navigating && (
            <SteerPanel
              {...common} isReady={chosen !== BY_HAND && state.running}
              onReady={() => {
                if (chosen === BY_HAND) choose('lqr');
                sim.send({type: 'run', running: true});
              }}
            />
          )}
          <ControllerPanel {...common} policies={state.policies} chosen={chosen} onChoose={choose} />
          {!navigating && scene.goals.length > 0 && (
            <Group
              title="Aim for" note="Where the controllers try to bring the system." kind="goal"
              sim={sim} controls={scene.goals} isDisabled={isDisabled}
            />
          )}
        </>
      ),
    },
    {id: 'push', name: 'Push', content: <Drives {...common} />},
    {
      id: 'setup', name: 'Setup', content: (
        <>
          <Group
            title="Start pose" note="Changing this resets the run." kind="start"
            sim={sim} controls={scene.start} isDisabled={isDisabled}
          />
          {scene.sensors.length > 0 && (
            <Group
              title="Sensors" note="Only the controller sees this noise. The plots show the true motion."
              kind="sensor" sim={sim} controls={scene.sensors} isDisabled={isDisabled}
            />
          )}
          {scene.hasFilter && <FilterSwitch sim={sim} isDisabled={isDisabled} />}
          <Group
            title="Physical settings" kind="param"
            note="These change the simulation straight away. The controllers are not told."
            sim={sim} controls={scene.params} isDisabled={isDisabled}
            presets={scene.presets} presetsName={scene.presetsName}
          />
        </>
      ),
    },
  ];
  if (scene.tasks.length > 0) {
    tabs.push({
      id: 'training', name: 'Training', content: (
        <TrainingPanel
          {...common} isDisabled={disconnected} state={state}
          onWatch={task => {
            choose(LEARNED + task);
            sim.send({type: 'reset'});
            sim.send({type: 'run', running: true});
          }}
        />
      ),
    });
  }

  return (
    <>
      <div className="control-tabs">
        <TabList role="tablist" aria-label="Controls" layout="fill" value={tab} onChange={setTab} hasDivider>
          {tabs.map(t => <Tab key={t.id} value={t.id} label={t.name} panelId={`panel-${t.id}`} />)}
        </TabList>
      </div>
      {/* Hidden panels stay in place: their sliders keep their values and the drive keys keep working. */}
      {tabs.map(t => (
        <div
          key={t.id} id={`panel-${t.id}`} role="tabpanel" aria-label={t.name} hidden={t.id !== tab}
          className="control-panel">
          <VStack gap={8}>{t.content}</VStack>
        </div>
      ))}
    </>
  );
}
