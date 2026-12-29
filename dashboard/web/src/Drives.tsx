import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {HStack} from '@astryxdesign/core/HStack';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/VStack';
import {useCallback, useEffect, useRef, useState} from 'react';
import {ControlSlider} from './ControlSlider';
import {type Drive, driveColour, type Scene, type Simulation} from './simulation';

/** The same key, with or without Shift. */
const isSame = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
const nameOf = (key: string) =>
  ({
    ArrowLeft: 'left arrow', ArrowRight: 'right arrow', ArrowUp: 'up arrow', ArrowDown: 'down arrow',
  })[key] ?? key.toUpperCase();

/** One push: a slider that springs back, and two buttons or keys to hold. */
function DrivePanel({sim, scene, drive, colour, isDisabled}: {
  sim: Simulation; scene: Scene; drive: Drive; colour: string; isDisabled: boolean;
}) {
  const [push, setPush] = useState(0);
  const [strength, setStrength] = useState(drive.max / 2);
  const held = useRef(new Set<-1 | 1>());

  const apply = useCallback(
    (value: number) => {
      setPush(value);
      sim.send({type: 'drive', id: drive.id, value});
    },
    [sim, drive.id],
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
      isSame(event.key, drive.keys[0]) ? -1 : isSame(event.key, drive.keys[1]) ? 1 : null;
    const down = (event: KeyboardEvent) => {
      const side = sideOf(event);
      if (side === null || event.ctrlKey || event.altKey || event.metaKey) return;
      // Arrow keys keep their usual job inside sliders, tabs and choices, and Shift with an
      // arrow key turns the 3D view.
      const target = event.target as Element;
      const isArrow = event.key.startsWith('Arrow');
      if (isArrow && target.closest('input, [role=slider], [role=radio], [role=tab]')) return;
      if (isArrow && event.shiftKey && target.closest('.view')) return;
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
      if (sim.state.scene !== scene) return; // another system is open now
      hold(-1, false);
      hold(1, false);
    };
    addEventListener('keydown', down, true);
    addEventListener('keyup', up, true);
    addEventListener('blur', release);
    return () => {
      removeEventListener('keydown', down, true);
      removeEventListener('keyup', up, true);
      removeEventListener('blur', release);
      release();
    };
  }, [sim, scene, drive, hold, isDisabled]);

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
    <VStack gap={3}>
      <HStack gap={2} vAlign="center">
        <span className="swatch" style={{background: `var(${colour})`}} aria-hidden="true" />
        <Heading level={2}>{drive.label}</Heading>
      </HStack>
      <ControlSlider
        control={{...drive, label: 'Push'}}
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
        {`Keys to hold: ${nameOf(drive.keys[0])} and ${nameOf(drive.keys[1])}.`}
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

/** Pushing by hand. Each drive listens to its own keys, so several can be held at once. */
export function Drives({sim, scene, isDisabled}: {sim: Simulation; scene: Scene; isDisabled: boolean}) {
  useEffect(() => {
    // After a mouse click on a slider, a tab or a controller, give the arrow keys back to pushing.
    // Moving there with Tab still leaves the arrow keys to that control.
    const unfocus = (event: globalThis.PointerEvent) => {
      if (event.pointerType !== 'mouse') return;
      setTimeout(() => {
        const focused = document.activeElement as HTMLElement | null;
        if (focused?.matches('[role=slider], [role=radio], [role=tab], input[type=radio], input[type=checkbox]')) focused.blur();
      });
    };
    addEventListener('click', unfocus as EventListener);
    addEventListener('pointerup', unfocus);
    return () => {
      removeEventListener('click', unfocus as EventListener);
      removeEventListener('pointerup', unfocus);
    };
  }, []);

  return (
    <>
      <Text type="supporting">
        Hold a button or its key, or drag a slider. A push ends when you let go. The keys work in every tab.
      </Text>
      {scene.drives.map((drive, i) => (
        <DrivePanel
          key={drive.id} sim={sim} scene={scene} drive={drive} colour={driveColour(i)}
          isDisabled={isDisabled}
        />
      ))}
    </>
  );
}
