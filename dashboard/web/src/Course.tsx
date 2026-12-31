import {Button} from '@astryxdesign/core/Button';
import {Heading} from '@astryxdesign/core/Heading';
import {Text} from '@astryxdesign/core/Text';
import {useEffect, useState} from 'react';
import type {Point, Simulation} from './simulation';

export function Course({sim, isDisabled, vehicle, active, trained, start}: {
  sim: Simulation; isDisabled: boolean; vehicle: boolean; active: boolean; trained: boolean; start: () => void;
}) {
  const [goal, setGoal] = useState<Point>([1.2, 0]);
  const [posts, setPosts] = useState<Point[]>([[0.6, 0]]);
  const [scenario, setScenario] = useState('static');
  const [placing, setPlacing] = useState(false);
  const [scan, setScan] = useState(sim.frame?.navigation);
  useEffect(() => {
    const timer = setInterval(() => setScan(sim.frame?.navigation), 100);
    return () => clearInterval(timer);
  }, [sim]);
  const update = (goal: Point, posts: Point[], next = scenario) => {
    setGoal(goal);
    setPosts(posts);
    sim.send({type: 'course', goal, posts: next === 'static' ? posts : [], scenario: next});
  };
  const live = active && !isDisabled ? scan : undefined;
  const dynamic = scenario !== 'static';
  const visiblePosts = dynamic ? (live?.scenario === scenario ? live.posts : []) : posts;
  const origin = live?.origin ?? [0, 0];
  return (
    <div className="course">
      <Heading level={2}>Navigate to a point</Heading>
      <Text type="supporting">{vehicle ? 'Scanning infrared · 120° · 0.8 m' : 'LiDAR · 360° · 2.5 m'}</Text>
      <label>Obstacle setup
        <select disabled={isDisabled} value={scenario} onChange={event => {
          const next = event.target.value;
          setScenario(next);
          setPlacing(false);
          update(goal, posts, next);
        }}>
          <option value="static">My fixed posts</option>
          <option value="crossing">Moving obstacle</option>
          <option value="sudden">Sudden obstacle</option>
        </select>
      </label>
      {dynamic ? <Text type="supporting">
        {scenario === 'crossing' ? 'A post crosses the route as you approach.' : 'A post appears ahead once you start moving.'}
        {' '}Try a target at least 1.2 m from the centre. Your fixed posts are hidden for this test.
      </Text> : <div>
        <Button size="sm" label="Set target" variant={!placing ? 'primary' : 'secondary'} onClick={() => setPlacing(false)} />
        <Button size="sm" label="Edit obstacles" variant={placing ? 'primary' : 'secondary'} onClick={() => setPlacing(true)} />
      </div>}
      <svg viewBox="-2 -2 4 4" aria-label="Course map in metres" onClick={event => {
        if (isDisabled) return;
        const box = event.currentTarget.getBoundingClientRect();
        const point: Point = [Math.round(80 * (event.clientX - box.left) / box.width - 40) / 20,
          Math.round(40 - 80 * (event.clientY - box.top) / box.height) / 20];
        const near = posts.findIndex(([x, y]) => Math.hypot(point[0] - x, point[1] - y) < 0.15);
        if (!placing) update(point, posts);
        else if (near >= 0) update(goal, posts.filter((_, i) => i !== near));
        else if (posts.length < 12) update(goal, [...posts, point]);
      }}>
        <g transform="scale(1 -1)">
          {[-1.5,-1,-0.5,0,0.5,1,1.5].map(d =>
            <path key={d} d={`M${d} -2v4 M-2 ${d}h4`} stroke={d ? '#dde5eb' : '#92a4b2'} strokeWidth=".012" />)}
          {live?.points.map(([x,y],i) => <line key={i} x1={origin[0]} y1={origin[1]} x2={x} y2={y} stroke="#159788" strokeWidth=".008" opacity=".45" />)}
          {visiblePosts.map(([x,y],i) => <circle key={i} cx={x} cy={y} r=".105" fill={dynamic ? '#913dcc' : '#c34e20'} />)}
          <circle cx={goal[0]} cy={goal[1]} r=".1" stroke="#00846e" fill="white" strokeWidth=".04" />
          <circle cx={origin[0]} cy={origin[1]} r=".08" fill="#175dc1" />
        </g>
      </svg>
      <Text type="supporting">{placing ? 'Tap to add or remove a post (up to 12).' : 'Tap the map to move the target. Each grid square is 0.5 m.'}</Text>
      <Text type="label">{`Target (${goal.join(', ')}) m`}</Text>
      {live && <Text type="supporting">{`${live.status} · ${live.distance.toFixed(2)} m to goal · ${live.nearest < live.reach ? live.nearest.toFixed(2) + ' m nearest' : 'No return'}`}</Text>}
      <Text type="supporting">{trained ? 'Uses your saved navigation policy.' : 'Uses built-in steering. Train your own under Training → Navigate.'}</Text>
      <Button label="Start navigation" isDisabled={isDisabled} onClick={() => {update(goal, posts); start()}} />
    </div>
  );
}
