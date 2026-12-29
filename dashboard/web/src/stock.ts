/* What stands on the shelves of the lab, chosen by wave function collapse: every compartment starts as
   "could be anything", the most certain one is decided, and its neighbours lose what no longer fits. */

export type Item = 'empty' | 'bin' | 'carton' | 'books' | 'wide-left' | 'wide-right' | 'tall-bottom' | 'tall-top';

/** What an item shows on each side. Two neighbours fit when the sides that touch are the same. A plain
 *  side is a divider or a board; the others run on into the next compartment. */
type Tile = {item: Item; weight: number; left: string; right: string; up: string; down: string};
const plain = {left: 'wall', right: 'wall', up: 'board', down: 'board'};
const TILES: Tile[] = [
  {...plain, item: 'empty', weight: 2},
  {...plain, item: 'bin', weight: 5},
  {...plain, item: 'carton', weight: 3},
  {...plain, item: 'books', weight: 2},
  {...plain, item: 'wide-left', weight: 2, right: 'open'},
  {...plain, item: 'wide-right', weight: 2, left: 'open'},
  {...plain, item: 'tall-bottom', weight: 1, up: 'open'},
  {...plain, item: 'tall-top', weight: 1, down: 'open'},
];

/** Repeatable random numbers from 0 to 1. */
export function dice(seed: number) {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** One try. Returns null when some compartment ends up with nothing that fits. */
function collapse(columns: number, rows: number, roll: () => number): Item[] | null {
  // Nothing may run on past the edge of the shelves.
  const cells = Array.from({length: columns * rows}, (_, i) => TILES.filter(tile =>
    (i % columns > 0 || tile.left === 'wall') && (i % columns < columns - 1 || tile.right === 'wall')
    && (i >= columns || tile.down === 'board') && (i < columns * (rows - 1) || tile.up === 'board')));
  const spread = (start: number) => {
    const queue = [start];
    while (queue.length) {
      const i = queue.pop()!;
      const x = i % columns;
      const sides: [boolean, number, keyof Tile, keyof Tile][] = [
        [x > 0, i - 1, 'left', 'right'], [x < columns - 1, i + 1, 'right', 'left'],
        [i >= columns, i - columns, 'down', 'up'], [i < columns * (rows - 1), i + columns, 'up', 'down'],
      ];
      for (const [exists, j, mine, theirs] of sides) {
        if (!exists) continue;
        const left = cells[j].filter(tile => cells[i].some(own => own[mine] === tile[theirs]));
        if (!left.length) return false;
        if (left.length < cells[j].length) {
          cells[j] = left;
          queue.push(j);
        }
      }
    }
    return true;
  };
  for (;;) {
    let next = -1;
    let least = Infinity;
    cells.forEach((cell, i) => {
      const doubt = cell.length + 0.5 * roll(); // ties are broken by chance
      if (cell.length > 1 && doubt < least) [next, least] = [i, doubt];
    });
    if (next < 0) return cells.map(([tile]) => tile.item);
    let pick = roll() * cells[next].reduce((sum, tile) => sum + tile.weight, 0);
    cells[next] = [cells[next].find(tile => (pick -= tile.weight) < 0) ?? cells[next][0]];
    if (!spread(next)) return null;
  }
}

/** Items for shelves, row by row from the bottom left. The same seed always gives the same shelves. */
export function stockShelves(columns: number, rows: number, seed: number): Item[] {
  const roll = dice(seed);
  for (let i = 0; i < 50; i++) {
    const items = collapse(columns, rows, roll);
    if (items) return items;
  }
  return Array<Item>(columns * rows).fill('empty');
}
