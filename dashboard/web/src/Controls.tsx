import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {HStack} from '@astryxdesign/core/HStack';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {Slider} from '@astryxdesign/core/Slider';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/VStack';
import {useCallback, useEffect, useRef, useState} from 'react';
import type {Control, Scene, Simulation} from './simulation';

const defaults = (controls: Control[]) =>
  Object.fromEntries(controls.map(c => [c.id, c.default]));

const decimals = (step: number) => String(step).split('.')[1]?.length ?? 0;

function show({step, unit}: Control, value: number) {
  const text = value.toFixed(decimals(step)).replace('-', '−');
  return unit.startsWith('°') ? text + unit : `${text} ${unit}`;
}

function ControlSlider({control, value, isDisabled, onChange, onChangeEnd}: {
  control: Control; value: number; isDisabled: boolean;
  onChange: (value: number) => void; onChangeEnd?: () => void;
}) {
  return (
    <Slider
      label={control.label}
      min={control.min}
      max={control.max}
      step={control.step}
      value={value}
      valueDisplay="text"
      marks={control.min < 0 ? [{value: 0}] : undefined}
      formatValue={v => show(control, v)}
      isDisabled={isDisabled}
      width="100%"
      onChange={(v: number) => onChange(Number(v.toFixed(decimals(control.step))))}
      onChangeEnd={onChangeEnd}
    />
  );
}

/** Pushing by hand: a slider that springs back, and buttons or arrow keys to hold. */
function DrivePanel({sim, scene, isDisabled}: {sim: Simulation; scene: Scene; isDisabled: boolean}) {
  const {drive} = scene;
  const [push, setPush] = useState(0);
  const [strength, setStrength] = useState(drive.max / 2);
  const held = useRef(new Set<-1 | 1>());

  const apply = useCallback(
    (value: number) => {
      setPush(value);
      sim.send({type: 'drive', value});
    },
    [sim],
  );
  const hold = useCallback(
    (side: -1 | 1, isHeld: boolean) => {
      if (held.current.has(side) === isHeld) return;
      if (isHeld) held.current.add(side);
      else held.current.delete(side);
      apply([...held.current].reduce<number>((sum, s) => sum + s, 0) * strength);
    },
    [apply, strength],
  );

  useEffect(() => {
    if (isDisabled) return;
    const sideOf = (event: KeyboardEvent) =>
      event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowRight' ? 1 : null;
    const down = (event: KeyboardEvent) => {
      const side = sideOf(event);
      if (side === null || event.ctrlKey || event.altKey || event.metaKey) return;
      // Arrow keys keep their usual job inside other sliders, tabs and choices.
      const target = event.target as Element;
      const isDrive = target.closest('[data-drive]');
      if (!isDrive && target.closest('input, [role=slider], [role=radio], [role=tab]')) return;
      event.preventDefault();
      event.stopPropagation();
      hold(side, true);
    };
    const up = (event: KeyboardEvent) => {
      const side = sideOf(event);
      if (side !== null) hold(side, false);
    };
    // Never leave a force on when the page can no longer see the key being released.
    const release = () => {
      hold(-1, false);
      hold(1, false);
    };
    // After a mouse click on a slider or a speed, give the arrow keys back to pushing.
    // Moving there with Tab still leaves the arrow keys to that control.
    const unfocus = (event: globalThis.PointerEvent) => {
      if (event.pointerType !== 'mouse') return;
      setTimeout(() => {
        const focused = document.activeElement as HTMLElement | null;
        if (focused?.matches('[role=slider], [role=radio]')) focused.blur();
      });
    };
    addEventListener('click', unfocus as EventListener);
    addEventListener('pointerup', unfocus);
    addEventListener('keydown', down, true);
    addEventListener('keyup', up, true);
    addEventListener('blur', release);
    return () => {
      removeEventListener('click', unfocus as EventListener);
      removeEventListener('pointerup', unfocus);
      removeEventListener('keydown', down, true);
      removeEventListener('keyup', up, true);
      removeEventListener('blur', release);
      release();
    };
  }, [hold, isDisabled]);

  const holdButton = (side: -1 | 1, label: string) => (
    <Button
      label={label}
      width="100%"
      isDisabled={isDisabled}
      onPointerDown={event => {
        if (event.button === 0) hold(side, true);
      }}
      onPointerUp={() => hold(side, false)}
      onPointerLeave={() => hold(side, false)}
      onPointerCancel={() => hold(side, false)}
      onContextMenu={event => event.preventDefault()}
      onKeyDown={event => {
        if (event.key === ' ' || event.key === 'Enter') hold(side, true);
      }}
      onKeyUp={() => hold(side, false)}
      onBlur={() => hold(side, false)}
    />
  );

  return (
    <VStack gap={3} data-drive="">
      <Heading level={2}>Push</Heading>
      <ControlSlider
        control={drive}
        value={push}
        isDisabled={isDisabled}
        onChange={apply}
        onChangeEnd={() => apply(0)}
      />
      <HStack gap={2}>
        {holdButton(-1, drive.negative)}
        {holdButton(1, drive.positive)}
      </HStack>
      <Text type="supporting">
        Hold a button or the left and right arrow keys. The slider springs back when you let go.
      </Text>
      <ControlSlider
        control={{...drive, label: 'Button and key strength', min: drive.step, step: drive.step}}
        value={strength}
        isDisabled={isDisabled}
        onChange={setStrength}
      />
    </VStack>
  );
}

function Group({title, note, sim, kind, controls, isDisabled}: {
  title: string; note: string; sim: Simulation; kind: 'start' | 'param' | 'gain';
  controls: Control[]; isDisabled: boolean;
}) {
  const [values, setValues] = useState(() => defaults(controls));
  const set = (id: string, value: number) => {
    setValues(old => ({...old, [id]: value}));
    sim.send({type: kind, id, value});
  };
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

/** Who drives: the user alone, or a controller with the user pushing against it. */
function ControllerPanel({sim, scene, isDisabled}: {sim: Simulation; scene: Scene; isDisabled: boolean}) {
  const [chosen, setChosen] = useState(BY_HAND);
  const controller = scene.controllers.find(c => c.id === chosen);
  return (
    <VStack gap={3}>
      <Heading level={2}>Control</Heading>
      <SegmentedControl
        label="Who controls the system"
        layout="fill"
        value={chosen}
        isDisabled={isDisabled}
        onChange={id => {
          setChosen(id);
          sim.send({type: 'controller', id: id === BY_HAND ? null : id});
        }}>
        <SegmentedControlItem value={BY_HAND} label="By hand" />
        {scene.controllers.map(c => <SegmentedControlItem key={c.id} value={c.id} label={c.name} />)}
      </SegmentedControl>
      <Text type="supporting">
        {controller
          ? `${controller.name} drives the cart. Your pushes disturb it.`
          : 'Only your pushes act on the system.'}
      </Text>
      {controller && (
        <Group
          key={controller.id} title={`${controller.name} gains`} kind="gain"
          note="These change the controller straight away."
          sim={sim} controls={controller.gains} isDisabled={isDisabled}
        />
      )}
    </VStack>
  );
}

export function Controls({sim, scene, isDisabled}: {sim: Simulation; scene: Scene; isDisabled: boolean}) {
  return (
    <VStack gap={8}>
      {scene.controllers.length > 0 && (
        <ControllerPanel sim={sim} scene={scene} isDisabled={isDisabled} />
      )}
      <DrivePanel sim={sim} scene={scene} isDisabled={isDisabled} />
      <Group
        title="Start pose" note="Changing this resets the run." kind="start"
        sim={sim} controls={scene.start} isDisabled={isDisabled}
      />
      <Group
        title="Physical settings" note="These change the simulation straight away." kind="param"
        sim={sim} controls={scene.params} isDisabled={isDisabled}
      />
    </VStack>
  );
}
