// 2.5e: the page of an NSX Manager (Jerem, 18 December 15:27: "I don't have nsx currently but plan to"): its Tier-1 gateways with their segments, the
// Tier-0 gateways with their way out, and what VPCs and overlay does not have: the segments on no Tier-1 gateway, and those on a VLAN.
import React from 'react';
import { USER, kit, n_of, when } from './kit.js';

const h = React.createElement;
const U = kit(USER);
const nets = (l) => l.map((x) => x.name + ' ' + x.cidr).join(', ');

export function NsxPage({ comp, call, go }) {
  const [d, setD] = React.useState(null);
  const at = ((comp.meta || {}).nsx || {}).at;
  React.useEffect(() => {
    let live = true;
    call('GET', '/api/components/' + comp.id + '/nsx').then(
      (x) => live && setD(x),
      (e) => live && setD({ error: e.message }),
    );
    return () => {
      live = false;
    };
  }, [comp.id, at]);
  if (!d) return U.wait('Reading what is known of this NSX Manager…');
  if (d.error) return U.bad(d.error);
  if (!d.at) return U.card('What it has', 'plain', U.h2('What it has'), U.muted('This NSX Manager was not read yet. Edit it, choose an account of the vault, then Save and read now.'));
  return U.card(
    'What it has',
    'plain',
    U.row(
      12,
      U.h2('What it has'),
      h('span', { style: { color: USER.muted } }, 'Read ' + when(d.at, true)),
      U.btn('VPCs and overlay', () => go('Vpcs'), { small: true }),
    ),
    d.t1s.length
      ? U.table(
          'Tier-1 gateways of ' + comp.name,
          [
            ['Tier-1 gateway', 22],
            ['Tier-0', 14],
            ['Routing', 22],
            ['Segments', 42],
          ],
          d.t1s.map((x) => ({
            key: x.name,
            cells: [
              h(React.Fragment, null, x.said, x.name !== x.said ? U.sub('Here: ' + x.name) : null),
              x.t0 || 'None',
              x.mode === 'nonat' ? 'It announces its segments' : x.t0 ? 'Behind NAT' : 'No way out',
              nets(x.subnets) || 'None yet',
            ],
          })),
          760,
        )
      : U.muted('No Tier-1 gateway.'),
    d.t0s.map((t) =>
      h(
        'p',
        { key: t.name, style: { margin: 0 } },
        h('b', { style: { fontWeight: 600 } }, 'Tier-0 ' + t.name),
        t.asn ? ', AS ' + t.asn : '',
        t.up.length ? ', to the outside by ' + t.up.map((u) => u.name + ' ' + u.ip).join(', ') : ', with no interface to the outside',
        t.peers.length ? '. BGP with ' + t.peers.map((p) => p.name + ' ' + p.ip + (p.asn ? ' (AS ' + p.asn + ')' : '')).join(', ') : '',
        '.',
      ),
    ),
    d.alone.length
      ? U.muted(
          n_of(d.alone.length, 'segment') +
            ' on no Tier-1 gateway: ' +
            d.alone.map((x) => x.name + ' ' + x.cidr + (x.on ? ' on ' + x.on : ', on nothing')).join('; ') +
            '. VPCs and overlay does not have ' +
            (d.alone.length === 1 ? 'it.' : 'them.'),
        )
      : null,
    d.vlans.length ? U.muted('On a VLAN: ' + d.vlans.map((x) => x.name + ' (' + x.vlans.join(', ') + ')').join(', ') + '.') : null,
    d.vcs.length ? U.muted('It works with ' + d.vcs.join(', ') + '.') : null,
  );
}
