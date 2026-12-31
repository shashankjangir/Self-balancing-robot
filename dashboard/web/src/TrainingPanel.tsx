import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {HStack} from '@astryxdesign/core/HStack';
import {RadioList, RadioListItem} from '@astryxdesign/core/RadioList';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/VStack';
import {useEffect, useRef, useState} from 'react';
import {ControlSlider} from './ControlSlider';
import type {Scene, Simulation, State, Training} from './simulation';

const MINUTES = {id: 'minutes', label: 'Training time', min: 1, max: 60, step: 1, default: 10, unit: 'min'};

const percent = (share: number) => `${Math.round(share * 100)}%`;
const count = (steps: number) => Math.round(steps).toLocaleString('en');
const clock = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

/** The average reward through a training run, drawn like the plots of the simulation. */
function ScoreCurve({training}: {training: Training}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const {scores, elapsed} = training;
  const course = training.task === 'navigate';

  useEffect(() => {
    const element = canvas.current!;
    const context = element.getContext('2d')!;
    const style = getComputedStyle(element);
    const token = (name: string) => style.getPropertyValue(name).trim();

    const draw = () => {
      const {clientWidth: width, clientHeight: height} = element;
      if (!width) return; // its tab is hidden
      const ratio = devicePixelRatio;
      element.width = Math.round(width * ratio);
      element.height = Math.round(height * ratio);
      context.scale(ratio, ratio);
      const left = 32;
      const bottom = height - 22;
      const yOf = (score: number) => bottom - score * (bottom - 8);
      const xOf = (i: number) => left + (scores.length > 1 ? i / (scores.length - 1) : 0) * (width - left - 5);

      context.font = `12px ${style.fontFamily}`;
      context.strokeStyle = token('--trace-grid');
      context.fillStyle = token('--trace-ink');
      context.textAlign = 'right';
      context.textBaseline = 'middle';
      for (const level of [0, 0.5, 1]) {
        const y = Math.round(yOf(level)) + 0.5;
        context.beginPath();
        context.moveTo(left, y);
        context.lineTo(width, y);
        context.stroke();
        context.fillText(String(level), left - 8, y);
      }
      context.textBaseline = 'alphabetic';
      context.textAlign = 'left';
      context.fillText(course ? '1' : '0:00', left, height - 4);
      context.textAlign = 'center';
      context.fillText(course ? 'Course attempts' : 'Practice time', (left + width) / 2, height - 4);
      context.textAlign = 'right';
      context.fillText(course ? String(scores.length) : clock(elapsed), width, height - 4);

      if (!scores.length) return;
      context.strokeStyle = context.fillStyle = token('--part-drive');
      context.lineWidth = 2;
      context.lineJoin = 'round';
      context.beginPath();
      scores.forEach((score, i) => context.lineTo(xOf(i), yOf(score)));
      context.stroke();
      context.beginPath();
      context.arc(xOf(scores.length - 1), yOf(scores.at(-1)!), 4, 0, 2 * Math.PI);
      context.fill();
    };
    draw();
    const sizer = new ResizeObserver(draw);
    sizer.observe(element);
    return () => sizer.disconnect();
  }, [scores, elapsed, course]);

  const latest = scores.at(-1);
  return (
    <VStack gap={1}>
      <Text type="label">{course ? 'Course score, from 0 to 1' : 'Average reward, from 0 to 1'}</Text>
      <canvas
        ref={canvas} className="score-plot" role="img"
        aria-label={`Plot of the average reward. The latest is ${latest?.toFixed(2) ?? 'not known yet'}.`}
      />
    </VStack>
  );
}

function Progress({training, title}: {training: Training; title: string}) {
  // The first test comes with the first score. Later tests are about 10 s apart.
  const isTested = training.scores.length >= (training.task === 'navigate' ? 3 : 1);
  return (
    <VStack gap={3}>
      <div aria-live="polite">
        <Heading level={2}>{title}</Heading>
        {training.message && training.state !== 'error' && <Text>{training.message}</Text>}
        {training.state === 'error' && (
          <Banner status="error" title={training.message || 'Training stopped because of an error.'} />
        )}
      </div>
      <dl className="facts">
        <dt><Text type="label">Time</Text></dt>
        <dd><Text hasTabularNumbers>{`${clock(training.elapsed)} of ${clock(training.minutes * 60)}`}</Text></dd>
        <dt><Text type="label">Practice steps</Text></dt>
        <dd><Text hasTabularNumbers>{count(training.steps)}</Text></dd>
        <dt><Text type="label">{training.task === 'navigate' ? 'Latest baseline success' : 'Lasts 10 s, last test'}</Text></dt>
        <dd><Text hasTabularNumbers>{isTested ? `${percent(training.survived)} of tries` : 'not tested yet'}</Text></dd>
      </dl>
      <ScoreCurve training={training} />
    </VStack>
  );
}

const TITLES = {
  running: 'Training now', done: 'Training finished', stopped: 'Training stopped', error: 'Training failed',
};

/** Training a policy, which the server does in a process of its own. */
export function TrainingPanel({sim, scene, state, isDisabled, onWatch}: {
  sim: Simulation; scene: Scene; state: State; isDisabled: boolean; onWatch: (task: string) => void;
}) {
  const {training, policies, systems} = state;
  const [task, setTask] = useState(scene.tasks[0].id);
  const [mode, setMode] = useState('live');
  const [minutes, setMinutes] = useState(MINUTES.default);
  const isRunning = training?.state === 'running';
  const isElsewhere = training !== null && training.system !== scene.id;
  const nameOf = (id: string) => scene.tasks.find(t => t.id === id)?.name ?? id;
  const elsewhere = systems.find(s => s.id === training?.system)?.name;

  return (
    <>
      <VStack gap={3}>
        <Heading level={2}>Train a policy</Heading>
        {isRunning && !isElsewhere && (
          <Text type="supporting">Switch modes anytime. Training continues from the same step.</Text>
        )}
        <RadioList label="Training mode" value={isRunning && !isElsewhere ? training.mode : mode}
          onChange={next => {
            setMode(next);
            if (isRunning && !isElsewhere) sim.send({type: 'training-mode', mode: next});
          }} isDisabled={isDisabled || (isRunning && isElsewhere)}>
          <RadioListItem value="live" label="Live Training"
            description={task === 'navigate' ? 'Watch the actual MuJoCo course trials.' : 'Follow one real training copy at 1×. Motion pauses during learning and tests.'} />
          <RadioListItem value="fast" label="Fast Training"
            description="Train at maximum speed in the background. Keep using the simulator." />
          <RadioListItem value="preview" label="Live Preview"
            description="Watch a separate trial with the latest policy, refreshed about every 3 seconds." />
        </RadioList>
        <RadioList
          label="What to learn" value={task} onChange={setTask} isDisabled={isDisabled || isRunning}>
          {scene.tasks.map(t => <RadioListItem key={t.id} value={t.id} label={t.name} description={t.note} />)}
        </RadioList>
        {task === 'navigate' && (
          <Text type="supporting">Each set mixes fixed posts, a moving obstacle and a sudden obstacle in random order. Targets and post counts vary each attempt. The first three attempts establish a baseline.</Text>
        )}
        <ControlSlider
          control={MINUTES} value={minutes} isDisabled={isDisabled || isRunning} onChange={setMinutes}
        />
        {policies[task] && !isRunning && (
          <Text type="supporting">{task === 'navigate' ? 'Search continues from the best saved steering parameters.' : 'A new run starts from nothing, and replaces the saved policy only if it does better.'}</Text>
        )}
        {isRunning ? (
          <Button
            label="Stop training" width="100%" isDisabled={isDisabled}
            onClick={() => sim.send({type: 'stop-training'})}
          />
        ) : (
          <Button
            label="Start training" variant="primary" width="100%" isDisabled={isDisabled}
            onClick={() => sim.send({type: 'train', task, minutes, mode})}
          />
        )}
        {isRunning && isElsewhere && (
          <Text type="supporting">
            {`${elsewhere ?? 'Another system'} is training now. Only one run can go at a time.`}
          </Text>
        )}
      </VStack>

      {training && training.state !== 'idle' && !isElsewhere && (
        <Progress training={training} title={`${TITLES[training.state]}: ${nameOf(training.task ?? '')}`} />
      )}

      <VStack gap={3}>
        <Heading level={2}>Saved policies</Heading>
        {scene.tasks.map(({id, name}) => {
          const policy = policies[id];
          return (
            <HStack key={id} gap={3} hAlign="between" vAlign="center">
              <VStack gap={0}>
                <Text type="label">{name}</Text>
                <Text type="supporting">
                  {policy
                    ? id === 'navigate' ? `Reached ${percent(policy.survived)} of goals in the saved set. ${count(policy.steps)} steps.`
                    : `Lasts 10 s in ${percent(policy.survived)} of test tries. ${count(policy.steps)} steps.`
                    : 'Not trained yet'}
                </Text>
              </VStack>
              {policy && (
                <Button
                  size="sm" label="Watch it" aria-label={`Watch it: ${name}`} isDisabled={isDisabled || isRunning}
                  onClick={() => onWatch(id)}
                />
              )}
            </HStack>
          );
        })}
        <Text type="supporting">Watch it puts the policy in control and starts a new run from the start pose.</Text>
      </VStack>
    </>
  );
}
