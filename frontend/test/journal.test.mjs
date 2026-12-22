// 2.6k: the journal of a project, in words: what the card says, My day, and the text to paste.
import { load } from './load.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const { asText, dayName, marks, moment, myDay, near } = await load('../src/core/journal.ts');
const now = new Date(2026, 11, 22, 17, 30).getTime(),
  H = 36e5,
  D = 24 * H;
let i = 0;
const note = (kind, text, ago, more = {}) => ({
  id: String(i++),
  at: now - ago,
  by: 'Alice',
  me: true,
  kind,
  text,
  party: '',
  num: '',
  url: '',
  day: '',
  closed: 0,
  closedBy: '',
  closedMe: false,
  ...more,
});

test('the days have names', () => {
  assert.equal(near('2026-12-22', now), 'Today');
  assert.equal(near('2026-12-25', now), 'Friday');
  assert.equal(dayName('2026-12-23', now), 'Tomorrow, 23 December');
  assert.equal(dayName('2026-12-13', now), '13 December');
  assert.equal(dayName('2025-06-02', now), '2 June 2025');
  assert.equal(moment(now - 6 * H, now), 'Today, 11:30');
});

test('the card says the last news, the tickets, what comes and a long silence', () => {
  const xs = [
    note('done', 'Hosts 1 and 2', 5 * H),
    note('works', 'Host 3 is back', H),
    note('ticket', 'Firmware', D, { party: 'Nutanix' }),
    note('plan', 'Host 4', H, { day: '2026-12-23' }),
    note('plan', 'Host 5', H, { day: '2026-12-23' }),
    note('plan', 'Forgotten', 9 * D, { day: '2026-12-20' }),
  ];
  const m = marks(xs, false, now);
  assert.equal(m.last.text, 'Host 3 is back');
  assert.deepEqual(
    m.tags.map((t) => t.t),
    ['1 ticket open, Nutanix', '2 things tomorrow', '1 thing planned, not done'],
  );
  const old = [note('problem', 'Port 12', 9 * D)];
  assert.deepEqual(
    marks(old, false, now).tags.map((t) => t.t),
    ['No news for 9 days'],
  );
  assert.deepEqual(marks(old, true, now).tags, []);
  assert.deepEqual(marks([], false, now), { last: undefined, tags: [] });
});

test('my day: what I did, what comes, the tickets, ready to paste', () => {
  const projects = [
    {
      title: 'Upgrade cluster-a',
      mine: true,
      notes: [
        note('works', 'Host 3 is back', H),
        note('done', 'By Bob', H, { me: false }),
        note('done', 'Yesterday', D),
        note('plan', 'Hosts 4 and 5', D, { day: '2026-12-23' }),
        note('plan', 'Checked the backup', 2 * D, { day: '2026-12-22', closed: now - 2 * H, closedMe: true }),
        note('plan', 'Far away', D, { day: '2027-02-01' }),
      ],
    },
    { title: 'Backup network', mine: false, notes: [note('ticket', 'Port 12 goes down', 9 * D, { party: 'Network team', num: '4711' }), note('ticket', 'Not mine', D, { me: false, party: 'X' })] },
  ];
  const d = myDay(projects, now);
  assert.deepEqual(
    [d.done, d.plans, d.tickets].map((x) => x.map((r) => r.n.text)),
    [['Host 3 is back', 'Checked the backup'], ['Hosts 4 and 5'], ['Port 12 goes down']],
  );
  assert.equal(
    asText(d, now),
    `Tuesday 22 December 2026

Done today
- Upgrade cluster-a. It works: Host 3 is back.
- Upgrade cluster-a. Done: Checked the backup.

Planned
- Tomorrow, 23 December, Upgrade cluster-a: Hosts 4 and 5.

Open tickets
- Backup network: Port 12 goes down. Network team, number 4711. Open for 9 days.
`,
  );
});
