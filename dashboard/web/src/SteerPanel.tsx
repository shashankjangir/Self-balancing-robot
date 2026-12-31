import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/VStack';
import {type PointerEvent, useEffect, useRef, useState} from 'react';
import type {Scene, Simulation} from './simulation';
import {BUTTON, readPad, Stick} from './steering';

const KEYS: Record<string, [number, number]> = {w: [0, 1], a: [-1, 0], s: [0, -1], d: [1, 0]};

const POLL_MS = 16; // a short press must not fall between two looks at the gamepad

/** Driving a robot with a gamepad, a stick on the screen, or the keys W, A, S and D. */
export function SteerPanel({sim, scene, isReady, onReady, isDisabled}: {
  sim: Simulation; scene: Scene; isReady: boolean; onReady: () => void; isDisabled: boolean;
}) {
  const isVehicle = scene.steering === 'vehicle';
  const [padName, setPadName] = useState<string | null>(null);
  const area = useRef<HTMLDivElement>(null);
  const knob = useRef<HTMLDivElement>(null);
  const drawn = useRef<[number, number]>([0, 0]); // the stick on the screen
  const keys = useRef(new Set<string>());

  useEffect(() => {
    if (isDisabled) return;
    const stick = new Stick(sim, isVehicle);
    let before = new Set<number>();
    const tick = () => {
      const pad = readPad(isVehicle);
      setPadName(pad?.name ?? null); // React ignores it while it stays the same
      let [right, forward] = drawn.current;
      for (const key of keys.current) {
        right += KEYS[key][0];
        forward += KEYS[key][1];
      }
      if (pad) {
        right += pad.right;
        forward += pad.forward;
        const isNew = (button: number) => pad.pressed.has(button) && !before.has(button);
        if (isNew(BUTTON.play)) sim.send({type: 'run', running: true});
        if (isNew(BUTTON.pause)) sim.send({type: 'run', running: false});
        if (isNew(BUTTON.menu)) sim.send({type: 'run', running: !sim.state.running});
        if (isNew(BUTTON.reset)) sim.send({type: 'reset'});
        before = pad.pressed;
      }
      const long = Math.max(1, Math.hypot(right, forward));
      [right, forward] = [right / long, forward / long];
      stick.move(right, forward);
      if (knob.current) knob.current.style.translate = `${(right * 100).toFixed(1)}% ${(-forward * 100).toFixed(1)}%`;
    };
    const down = (event: KeyboardEvent) => {
      const key = event.key.toLowerCase();
      if (!(key in KEYS) || event.ctrlKey || event.altKey || event.metaKey) return;
      if ((event.target as Element).closest('input, textarea, [contenteditable]')) return;
      keys.current.add(key);
    };
    const up = (event: KeyboardEvent) => keys.current.delete(event.key.toLowerCase());
    // Never keep driving when the page can no longer see the stick.
    const release = () => {
      keys.current.clear();
      drawn.current = [0, 0];
      stick.move(0, 0);
    };
    addEventListener('keydown', down);
    addEventListener('keyup', up);
    addEventListener('blur', release);
    // Not with each picture: a page behind another window draws only once a second.
    const timer = setInterval(tick, POLL_MS);
    return () => {
      clearInterval(timer);
      removeEventListener('keydown', down);
      removeEventListener('keyup', up);
      removeEventListener('blur', release);
      release();
    };
  }, [sim, isVehicle, isDisabled]);

  const drag = (event: PointerEvent) => {
    if (isDisabled || !area.current?.hasPointerCapture(event.pointerId)) return;
    const box = area.current.getBoundingClientRect();
    const reach = box.width / 3; // the knob is a third of the pad wide
    const right = (event.clientX - box.left - box.width / 2) / reach;
    const forward = (box.top + box.height / 2 - event.clientY) / reach;
    const long = Math.max(1, Math.hypot(right, forward));
    drawn.current = [right / long, forward / long];
  };
  const letGo = () => {
    drawn.current = [0, 0];
  };

  return (
    <VStack gap={3}>
      <Heading level={2}>Drive it</Heading>
      <Text type="supporting">
        <span role="status">
          {padName
            ? `${padName} is connected. ${isVehicle ? 'Left stick drives, either stick turns.' : 'The left stick rolls it.'} A or cross plays, B or circle pauses.`
            : 'Connect a gamepad to this computer by Bluetooth or cable, then press any button on it.'}
        </span>
      </Text>
      <div
        className="stick" ref={area} aria-hidden="true"
        onPointerDown={event => {
          if (event.button !== 0) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          drag(event);
        }}
        onPointerMove={drag} onPointerUp={letGo} onPointerCancel={letGo} onLostPointerCapture={letGo}>
        <div className="stick-knob" ref={knob} />
      </div>
      <Text type="supporting">
        {`Or drag this stick, or hold W, A, S and D. ${isVehicle ? 'Up is forwards for the robot.' : 'Up is away from you.'}`}
      </Text>
      {!isReady && (
        <Button label="Balance it and start" isDisabled={isDisabled} onClick={onReady} />
      )}
    </VStack>
  );
}
