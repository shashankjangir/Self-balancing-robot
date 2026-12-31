import {useState} from 'react';
import type {Guess} from './simulation';
import './sily.css';

const groups = {
  Drive: [
    'Wheels, tyres and hubs',
    'Motors and transmission',
    'Motor controllers',
    'Wheel feedback',
    'Bearings and axle hardware',
  ],
  Frame: [
    'Chassis and mounts',
    'Suspension links and pivots',
    'Springs and dampers',
    'Rear rail and handle',
    'Kickstand and actuator',
    'Armour and panel clips',
    'Fasteners, seals and bumpers',
  ],
  Power: [
    'Removable pack and protection',
    'Battery tray and latch',
    'Converters and distribution',
    'Current and voltage monitor',
    'Wiring, connectors and fuses',
    'Onboard charging contacts',
  ],
  Compute: [
    'Raspberry Pi 5 · 4 GB',
    'Pi cooling and storage',
    'Balance MCU',
    'Expression MCU',
    'PCB and interconnects',
    'Power, stop and privacy controls',
  ],
  Sensing: ['IMU', 'Depth camera', 'LiDAR', 'Rear camera', 'Proximity sensors', 'Microphones'],
  Character: [
    'Helmet, visor and ears',
    'Pan and tilt mechanism',
    'Face displays',
    'Speaker and amplifier',
    'Headlights, tail lights and LEDs',
  ],
  'Off robot': ['Dock and alignment cradle', 'Charger', 'Handheld controller or transmitter'],
};
const key = 'sily.parts.v1';
const statuses = ['Open', 'Candidate', 'Selected', 'Owned', 'Included elsewhere', 'Omitted'];
type Part = {group: string; item: string; status: string; model: string; qty: string; grams: string};
const initial: Part[] = Object.entries(groups).flatMap(([group, items]) =>
  items.map((item) => {
    const pi = item.startsWith('Raspberry');
    return {group, item, status: pi ? 'Owned' : 'Open', model: pi ? item : '', qty: pi ? '1' : '', grams: ''};
  }),
);
const included = (p: Part) => ['Selected', 'Owned'].includes(p.status);
const complete = (p: Part) =>
  p.item.trim() &&
  p.model.trim() &&
  (included(p)
    ? Number.isInteger(+p.qty) && +p.qty > 0
    : ['Included elsewhere', 'Omitted'].includes(p.status));
function valid(data: unknown): data is Part[] {
  return (
    Array.isArray(data) &&
    data.length >= initial.length &&
    data.every(
      (p, i) =>
        p &&
        Object.keys(initial[0]).every((k) => typeof p[k] === 'string') &&
        Object.hasOwn(groups, p.group) &&
        statuses.includes(p.status) &&
        (i >= initial.length || (p.item === initial[i].item && p.group === initial[i].group)),
    )
  );
}
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null');
    if (valid(saved)) return saved;
  } catch {
    /* Local storage may be disabled. */
  }
  return initial;
}

export function SilyParts() {
  const [parts, setParts] = useState<Part[]>(load);
  const [group, show] = useState('Drive');
  const [message, notify] = useState('');
  const unresolved = parts.filter((p) => !complete(p)).length;
  const onboard = parts.filter((p) => included(p) && p.group !== 'Off robot');
  const weighed = onboard.filter((p) => +p.grams > 0 && Number.isFinite(+p.grams));
  const total =
    !unresolved && onboard.length && weighed.length === onboard.length
      ? (weighed.reduce((sum, p) => sum + +p.grams * +p.qty, 0) / 1000).toLocaleString('en-IN', {
          maximumFractionDigits: 6,
        }) + ' kg'
      : 'Pending';
  function save(next: Part[]) {
    setParts(next);
    try {
      localStorage.setItem(key, JSON.stringify(next));
      notify('Saved on this browser');
    } catch {
      notify('Browser storage unavailable. Export to keep edits.');
    }
  }
  function update(index: number, patch: Partial<Part>) {
    save(
      parts.map((p, i) =>
        i !== index
          ? p
          : {
              ...p,
              ...patch,
              grams:
                patch.status !== undefined || patch.model !== undefined || patch.item !== undefined
                  ? ''
                  : (patch.grams ?? p.grams),
            },
      ),
    );
  }
  function download() {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(parts, null, 2)], {type: 'application/json'}));
    link.download = 'SILy-parts.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  return (
    <section className="sily">
      <header>
        <div>
          <small>SILy / 01</small>
          <h2>Parts register</h2>
        </div>
        <div>
          <small>Decisions</small>
          <strong>
            {parts.length - unresolved} / {parts.length}
          </strong>
        </div>
        <div>
          <small>Robot mass</small>
          <strong>{total}</strong>
        </div>
      </header>
      <p>
        {unresolved
          ? 'Choose each part and quantity before weighing. For bundled or omitted parts, note where they are counted or why they are omitted.'
          : 'Weigh each onboard item in grams. Enter the weight of one unit. Off-robot equipment is excluded.'}
      </p>
      <nav>
        {Object.keys(groups).map((g) => (
          <button key={g} aria-pressed={group === g} onClick={() => show(g)}>
            {g}
          </button>
        ))}
      </nav>
      {group === 'Drive' && (
        <aside>
          Indian candidates ·{' '}
          <a
            href="https://motorkit.in/naks-24v-350watt-bldc-10-inch-wheel-hub-motor"
            target="_blank"
            rel="noreferrer"
          >
            NAKS 24 V
          </a>{' '}
          or{' '}
          <a
            href="https://robokits.co.in/e-bike/hub-motor/10inch-36v-350w-brushless-bldc-hub-motor-with-tyre-for-e-bike-and-hoverboard"
            target="_blank"
            rel="noreferrer"
          >
            Robokits 36 V
          </a>
          . Check actual diameter, feedback and torque curves before selection.
        </aside>
      )}
      {group === 'Compute' && (
        <aside>ESP32 boards owned. Confirm variants and quantities from photos before assigning roles.</aside>
      )}
      <div className="sily-table">
        <table>
          <thead>
            <tr>
              {['Component', 'Decision', 'Model / supplier / note', 'Qty', 'Measured g/unit'].map((label) => (
                <th key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {parts.map(
              (p, i) =>
                p.group === group && (
                  <tr key={i}>
                    <td>
                      {i < initial.length ? (
                        p.item
                      ) : (
                        <input
                          aria-label="New part"
                          value={p.item}
                          onChange={(e) => update(i, {item: e.target.value})}
                        />
                      )}
                    </td>
                    <td>
                      <select
                        aria-label={p.item + ' decision'}
                        value={p.status}
                        onChange={(e) => update(i, {status: e.target.value})}
                      >
                        {statuses.map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <input
                        aria-label={p.item + ' model'}
                        value={p.model}
                        placeholder="Enter details"
                        onChange={(e) => update(i, {model: e.target.value})}
                      />
                    </td>
                    <td>
                      <input
                        aria-label={p.item + ' quantity'}
                        type="number"
                        min="1"
                        disabled={statuses.indexOf(p.status) > 3}
                        value={p.qty}
                        onChange={(e) => update(i, {qty: e.target.value})}
                      />
                    </td>
                    <td>
                      <input
                        aria-label={p.item + ' grams'}
                        type="number"
                        min="0"
                        step="any"
                        disabled={!!unresolved || !included(p) || group === 'Off robot'}
                        value={p.grams}
                        onChange={(e) => update(i, {grams: e.target.value})}
                      />
                    </td>
                  </tr>
                ),
            )}
          </tbody>
        </table>
      </div>
      <footer>
        <button
          onClick={() => save([...parts, {group, item: '', model: '', status: 'Open', qty: '', grams: ''}])}
        >
          + Add part
        </button>
        <button onClick={download}>Export JSON</button>
        <button onClick={() => document.getElementById('sily-file')?.click()}>Import JSON</button>
        <input
          hidden
          id="sily-file"
          type="file"
          accept=".json"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = '';
            if (!file) return;
            try {
              const data = JSON.parse(await file.text());
              if (!valid(data)) throw Error();
              if (confirm('Replace the current SILy register with this file?')) save(data);
            } catch {
              notify('Invalid parts file. No changes made.');
            }
          }}
        />
        <span role="status">{message || 'Stored in this browser. Export for the lab PC.'}</span>
      </footer>
    </section>
  );
}

/** What the rough simulation weighs. Kept apart from the register, which holds only measured weights. */
export function SilyGuesses({guesses}: {guesses: Guess[]}) {
  const total = (level: 'low' | 'middle' | 'high') =>
    guesses.reduce((sum, g) => sum + g[level] * g.count, 0).toFixed(1);
  return (
    <section className="sily is-guesses">
      <h2>Guessed weights</h2>
      <p>
        The simulation starts from the middle guess. Change to the light or heavy one in the simulation, under
        Setup. These numbers never enter the parts register.
      </p>
      <div className="sily-table">
        <table>
          <thead>
            <tr>
              {['Parts', 'Light guess', 'Middle guess', 'Heavy guess'].map((label) => (
                <th key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {guesses.map((g) => (
              <tr key={g.part}>
                <td>{g.count > 1 ? `${g.part} (${g.count} of them)` : g.part}</td>
                <td>{g.low.toFixed(2)} kg</td>
                <td>{g.middle.toFixed(2)} kg</td>
                <td>{g.high.toFixed(2)} kg</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th>Whole robot</th>
              <td>{total('low')} kg</td>
              <td>{total('middle')} kg</td>
              <td>{total('high')} kg</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p>
        Only the wheel guess leans on a shop figure: Robokits lists 2.96 kg for a 10 inch hub motor with its
        tyre. The guesses are in <code>systems/sily/sily.py</code>.
      </p>
    </section>
  );
}
