import React from 'react';
import { kubeBanner } from '../clouds';
import { act, call, cookieMessage, load } from '../core/api';
import { adDate, daysUntil, endText } from '../core/dates';
import { keep, look } from '../core/kept';
import { MAINT_PAGES, RED, TITLES, compHref, go, keepAfter, takeAfter } from '../core/router';
import { hiddenMenu, managesPage, seesPage } from '../core/menus';
import { S, nOf, set, setRoot, toast, untoast } from '../core/state';
import { LockedPage, roBanner } from '../keys';
import { Closed } from '../pages/Closed';
import { RedClosed } from '../pages/RedClosed';
import { ClusterPage, VmPage } from '../views22';
import { TasksPanel } from './TasksPanel';
import { isOpen, isPage, openPage, readAhead, thePage } from './pages';
import type { FirstStartStep } from '../core/answers';
import type { MouseEvent } from 'react';

export interface AppState {
  page: string;
  n: number;
}

export const adLater = () => {
  try {
    return localStorage.getItem('it-factory-adpw-later') || '';
  } catch (e) {
    return '';
  }
};

// The banner before the AD password ends: from the number of days an admin chose, red in the last 3
// 2.4c: a kubeconfig's certificate ends in 30 days or less: a reminder on every page, until tomorrow if asked
export function kubeLater() {
  try {
    return localStorage.getItem('it-factory-kube-later');
  } catch (e) {
    return '';
  }
}

export function adBanner() {
  const a = S.adpw;
  if (!a || !a.banner || !a.ends) return null;
  const d = daysUntil(a.ends);
  if (d > a.warn || adLater() === new Date().toDateString()) return null;
  return {
    urgent: d <= 3,
    text: 'Your AD password ends on ' + adDate(a.ends) + (d <= 0 ? ', today.' : d === 1 ? ', tomorrow.' : ', in ' + d + ' days.'),
    more: a.mine ? '' : ' Change it in Windows: Ctrl+Alt+Del, Change a password.',
  };
}

// Column widths. Drag the right edge of a column title to change its width; double-click it to go back to the usual widths.
// Kept for each person (prefs.cols), for each table of each page, so the same table opens the same way on any PC.
export const colKey = (tb: Element, i: number) => {
  const page = location.hash.slice(1).split('/')[0] || 'Main';
  const hs = [...tb.querySelectorAll('thead th')].map((x) => (x.textContent || '').replace(/[▲▼]/g, '').trim().slice(0, 20)).join('|');
  return (page + '#' + i + ':' + hs).slice(0, 120);
};

export function saveCols(key: string, widths: number[]) {
  S.prefs = { ...(S.prefs || {}), cols: { ...(S.prefs?.cols || {}), [key]: widths } };
  if (!widths.length) delete S.prefs.cols![key];
  call('PUT', '/api/me/prefs', { cols: { key, widths } }).catch(() => {});
}

export function fitCols(tb: any, widths: undefined | number[] | null) {
  const ths = [...tb.querySelectorAll('thead tr:first-child > th')];
  if (!widths || widths.length !== ths.length) {
    if (tb.dataset.sized) {
      tb.style.tableLayout = '';
      tb.style.width = tb.dataset.w0 || '';
      tb.style.minWidth = tb.dataset.mw0 || '';
      ths.forEach((x: any) => {
        x.style.width = x.dataset.w0 || '';
      });
      delete tb.dataset.sized;
    }
    return;
  }
  if (!tb.dataset.sized) {
    tb.dataset.w0 = tb.style.width;
    tb.dataset.mw0 = tb.style.minWidth;
    ths.forEach((x: any) => {
      x.dataset.w0 = x.style.width;
    });
    tb.dataset.sized = '1';
  }
  tb.style.tableLayout = 'fixed';
  tb.style.width = widths.reduce((a, b) => a + b, 0) + 'px';
  tb.style.minWidth = '0';
  ths.forEach((x, k) => {
    (x as any).style.width = widths[k] + 'px';
  });
}

export function sizeTables() {
  if (!S.ready) return;
  document.querySelectorAll('main table.t').forEach((tb, i) => {
    const ths = [...tb.querySelectorAll('thead tr:first-child > th')];
    if (ths.length < 2) return;
    const key = colKey(tb, i);
    fitCols(tb, S.prefs?.cols?.[key]);
    ths.forEach((th, k) => {
      if (th.querySelector(':scope > .colgrip')) return;
      if (getComputedStyle(th).position === 'static') (th as any).style.position = 'relative';
      const g = document.createElement('span');
      g.className = 'colgrip';
      g.setAttribute('aria-hidden', 'true');
      g.title = 'Drag to change the width. Double-click: the usual widths.';
      g.addEventListener('pointerdown', (e) => {
        e.preventDefault();
        e.stopPropagation();
        g.setPointerCapture(e.pointerId);
        const all = [...tb.querySelectorAll('thead tr:first-child > th')],
          start = all.map((x) => Math.round(x.getBoundingClientRect().width)),
          x0 = e.clientX,
          z = parseFloat(document.body.style.zoom) || 1;
        let w = start.slice(),
          moved = false;
        const move = (ev: MouseEvent<HTMLElement>) => {
          if (Math.abs(ev.clientX - x0) < 3 && !moved) return;
          moved = true;
          w = start.slice();
          w[k] = Math.max(48, Math.round(start[k] + (ev.clientX - x0) / z));
          fitCols(tb, w);
        };
        const up = () => {
          g.removeEventListener('pointermove', move as any);
          g.removeEventListener('pointerup', up);
          g.removeEventListener('pointercancel', up);
          if (moved) saveCols(colKey(tb, i), w);
        };
        g.addEventListener('pointermove', move as any);
        g.addEventListener('pointerup', up);
        g.addEventListener('pointercancel', up);
      });
      g.addEventListener('click', (e) => e.stopPropagation());
      g.addEventListener('dblclick', (e) => {
        e.preventDefault();
        e.stopPropagation();
        fitCols(tb, null);
        saveCols(colKey(tb, i), []);
      });
      th.appendChild(g);
    });
  });
}

// 2.2: the page of a cluster or of a VM, on top of any page: from the map, Environments, Components or another VM
export function overlay() {
  const o: any = S.over,
    close = () => set({ over: null });
  const to = {
    subnet: (id: string) => {
      S.netOpen = id;
      S.netIp = '';
      set({ over: null });
      go(S.role === 'Admin' ? 'NetAdmin' : 'Network');
    },
    page: (id: string) => {
      set({ over: null });
      location.hash = compHref(id);
    },
    cluster: (id: string) => set({ over: { k: 'cl', id, tab: 'ov' } }),
    vm: (cl: any, id: string) => set({ over: { k: 'vm', cl, id, from: o } }),
    // 2.7c: this VM in Live monitoring, for who sees that menu
    live: seesPage('Live')
      ? (cl: string, id: string) => {
          set({ over: null });
          location.hash = '#Live/vm/' + encodeURIComponent(`v:${cl}:${id}`);
        }
      : null,
    prism: (id: string) => {
      const pc = S.elements.find((e) => e.id === id);
      return (pc && (pc.meta as any)?.prism?.url) || '';
    },
  };
  if (o!.k === 'cl') {
    const c = S.elements.find((e) => e.id === o!.id);
    if (!c) return null;
    return (
      <ClusterPage
        key={'cl' + o!.id}
        c={c}
        list={S.elements}
        subnets={S.subnets}
        tab={o!.tab || 'ov'}
        setTab={(t: any) => set({ over: { ...o, tab: t } as any })}
        close={close}
        openVm={(cl: any, id: string) => set({ over: { k: 'vm', cl, id, from: o } })}
        loadVms={(id: string) => call('GET', `/api/clusters/${id}/vms`)}
        call={call}
        go={to}
        admin={S.role === 'Admin'}
        makeComps={async (id: string, ids: string[]) => {
          const r = await act('POST', `/api/clusters/${id}/vms/components`, { ids });
          if (r && r.made) toast(nOf(r.made.length, 'VM is', 'VMs are') + ' components now' + (r.skipped.length ? '; already components: ' + r.skipped.join(', ') : ''));
          return !!r;
        }}
      />
    );
  }
  return (
    <VmPage
      key={'vm' + o!.cl + '/' + o!.id}
      cl={o!.cl}
      id={o!.id}
      close={close}
      back={o!.from ? () => set({ over: o!.from }) : null}
      backLabel={o!.from ? (o!.from.k === 'cl' ? 'Back to the cluster' : 'Back to the VM before') : ''}
      load={(cl: any, id: string) => call('GET', `/api/clusters/${cl}/vms/${encodeURIComponent(id)}`)}
      go={to}
    />
  );
}

// before someone is signed in: the sign-in page, the notice to accept, or the phone code
export const before = (p: string) => (p === 'Code' && S.pending && S.pending.code ? p : p === 'Notice' && ((S.pending && S.pending.notice) || S.pub.look?.accept) ? p : 'Login');

export class App extends React.Component<object, AppState> {
  componentDidUpdate() {
    setTimeout(sizeTables);
  }
  componentWillUnmount() {
    if ((this as any).mo) (this as any).mo.disconnect();
  }
  state: AppState = { page: 'Login', n: 0 };
  read() {
    const [p, a, b] = location.hash
      .slice(1)
      .split('/')
      .map((x) => {
        try {
          return decodeURIComponent(x);
        } catch (e) {
          return '';
        }
      });
    if (p === 'CompPage' && a) S.compId = a;
    // 2.5a (Jerem, 18 December 15:23): a component opened from Administration, Components goes back there, also after Edit and Save
    // 2.6b (Jerem, 20 December 2026, 20:42): and any other page it was opened from, with what that page showed
    if (!['', 'CompPage', 'CompEdit', 'ClusterNew', 'ClusterNet', 'Login', 'Code', 'Notice'].includes(p)) keep('comp.from', location.hash.slice(1));
    if (p === 'CertAdmin' && a) S.trustAddr = a; // 2.4f: opened by "Look at its certificates" of a directory, in a new tab
    if (p === 'DepMap') {
      S.focus = a ? { id: a, lv: ['1', '2', 'all'].includes(b) ? b : '1' } : null;
      if (a) {
        const c = S.elements.find((x) => x.id === a);
        S.mapView = 'map';
        S.mapSel = a;
        S.mapAlso = [];
        if (c && c.part && !S.unfold.includes(c.part)) S.unfold = S.unfold.concat(c.part);
      }
    }
    if (S.ready && MAINT_PAGES.includes(p) && isPage(p) && !(S.mv && S.mv.on)) return 'MaintLocked';
    if (S.ready && S.role === 'Business' && !['Business', 'MyText', 'MyCode', 'MyAdPassword', 'Code', 'Login'].includes(p)) return 'Business'; // 2.3c: the Business view only
    if (S.ready && hiddenMenu(p)) return 'Hidden'; // 2.6d: a menu not given to this person's groups
    if (S.ready && p === 'RedButton' && !(S.red && S.red.member)) return 'Main';
    return !S.ready ? before(p) : !isPage(p) || p === 'Login' || p === 'Notice' || (S.role === 'User' && RED.includes(p) && !managesPage(p)) ? 'Main' : p;
  }
  async componentDidMount() {
    let pend = 0;
    (this as any).mo = new MutationObserver(() => {
      if (!pend)
        pend = requestAnimationFrame(() => {
          pend = 0;
          sizeTables();
        });
    });
    (this as any).mo.observe(document.body, { childList: true, subtree: true });
    setRoot(this);
    await look();
    const wanted = location.hash.slice(1);
    if (!(await load())) {
      keepAfter(wanted);
      if (!S.closed) S.loginMsg = cookieMessage();
    } else {
      const after = takeAfter();
      if (after && /^(Main)?$/.test(wanted)) location.hash = after;
    }
    S.started = true;
    await this.move();
    readAhead();
    window.addEventListener('hashchange', () => {
      if (S.ready && !S.closed) load();
      this.move();
    });
    // a menu entry always opens the first view of its page, even when that page is already open
    document.addEventListener('click', (e) => {
      const a = (e.target! as any).closest && (e.target! as any).closest('nav a[href^="#"]');
      if (!a) return;
      if (a.getAttribute('href') === '#Network') {
        S.netOpen = null;
        S.netIp = '';
      }
      if (a.getAttribute('href') === location.hash) this.move();
    });
    window.addEventListener('focus', () => {
      if (S.ready && !S.closed && !(S.maint as any).moving) load();
    });
  }
  turn = 0;
  async move() {
    const turn = ++this.turn;
    const to = this.read();
    if (!isOpen(to)) await openPage(to); // its file, the first time: the page before stays until it is here
    if (turn !== this.turn) return;
    const from = this.state.page,
      page = this.read();
    // 2.4f: a page that a step of First start opened shows the way back (Jerem, 18 December 12:43)
    if (page === 'FirstStart') S.fsBack = null;
    else if (from === 'FirstStart' && S.fsSteps) {
      const on = (x: FirstStartStep) => x.page === page || x.page2 === page,
        i = S.fsSteps.findIndex((x) => !x.done && on(x)),
        j = i >= 0 ? i : S.fsSteps.findIndex(on);
      if (j >= 0) S.fsBack = { n: j + 1, title: S.fsSteps[j].title };
    }
    this.setState({ page, n: this.state.n + 1 });
    window.scrollTo(0, 0);
  }
  render() {
    if (!S.started) return <div className="wait">Opening</div>;
    const p = !S.ready ? before(this.state.page) : ['Login', 'Notice'].includes(this.state.page) ? 'Main' : this.state.page,
      m = S.maint,
      admin = S.role === 'Admin';
    document.title = TITLES[S.closed ? 'Closed' : p] + ', ' + S.app;
    return (
      <>
        {S.ready && !S.closed && m.on && (
          <div className="maint" role="status">
            <span>
              <strong>{admin ? 'Maintenance is on. ' : 'Read only. '}</strong>
              {admin ? (m.mode === 'closed' ? 'Users see the maintenance page.' : 'Users can look but not change anything.') : m.msg + ' ' + endText(m.until)}
            </span>
            {S.mv &&
              S.mv.on && // 2.3: Maintenance mode is in the Maintenance view
              p !== 'Maintenance' &&
              p !== 'Database' && (
                <button type="button" onClick={() => act('PUT', '/api/maintenance', { on: false, mode: m.mode, msg: m.msg }, 'Maintenance is off')}>
                  Turn off
                </button>
              )}
          </div>
        )}
        {S.ready && !S.closed && roBanner(S.ro, go, !!(S.mv && S.mv.on))}
        {/* 2.4b: a read-only server's banner; the alarms of the read-only servers on the primary */}
        {/* 2.4b: a read-only server's banner; the alarms of the read-only servers on the primary */}
        {S.ready && !S.closed && admin && S.fsBack && p !== 'FirstStart' && (
          <div className="maint" role="status" style={{ background: '#eef2f7', color: '#1f3a5a' }}>
            <span>
              <strong>{'First start, step ' + S.fsBack.n + ': '}</strong>
              {S.fsBack.title + '.'}
            </span>
            <button type="button" onClick={() => go('FirstStart')}>
              Back to First start
            </button>
          </div>
        )}
        {S.ready && !S.closed && adBanner() && (
          <div className={'maint adpw' + (adBanner()!.urgent ? ' urgent' : '')} role="status">
            <span>
              <strong>{adBanner()!.text}</strong>
              {adBanner()!.more}
            </span>
            {S.adpw.mine && p !== 'MyAdPassword' && (
              <button type="button" onClick={() => go('MyAdPassword')}>
                Change it now
              </button>
            )}
            <button
              type="button"
              className="later"
              onClick={() => {
                try {
                  localStorage.setItem('it-factory-adpw-later', new Date().toDateString());
                } catch (e) {}
                set({});
              }}
            >
              Remind me tomorrow
            </button>
          </div>
        )}
        {S.ready && !S.closed && kubeLater() !== new Date().toDateString() && kubeBanner(S.secrets) && (
          <div className="maint adpw" role="status">
            <span>
              <strong>{kubeBanner(S.secrets)}</strong>
            </span>
            {p !== 'MySecrets' && (
              <button type="button" onClick={() => go('MySecrets')}>
                My secrets
              </button>
            )}
            <button
              type="button"
              className="later"
              onClick={() => {
                try {
                  localStorage.setItem('it-factory-kube-later', new Date().toDateString());
                } catch (e) {}
                set({});
              }}
            >
              Remind me tomorrow
            </button>
          </div>
        )}
        {S.redShut || (!S.ready && S.pub && S.pub.red && S.pub.red.on && !S.redLogin) ? (
          <RedClosed at={(S.redShut && S.redShut.at) || (S.pub.red && S.pub.red.at) || ''} />
        ) : S.closed ? (
          <Closed page="Closed" key="closed" />
        ) : !S.ready && S.pub && S.pub.readonly && !S.pub.readonly.open ? ( // 2.4b: a read-only server waits for its keys
          <LockedPage key="locked" pub={S.pub} call={call} />
        ) : (
          thePage(p, p + this.state.n + S.role + (p === 'Login' ? S.loginMsg : ''), () => this.setState({}))
        )}
        {S.ready && !S.closed && S.over && overlay()}
        {S.ready && !S.closed && !['Login', 'Code', 'Notice'].includes(p) && <TasksPanel key="tasks" />}
        <div className="toast" role="status" style={{ opacity: S.toast ? 1 : 0, pointerEvents: S.toast ? 'auto' : 'none' }} onClick={untoast} title={S.toast ? 'Click to close' : undefined}>
          <span>{S.toast}</span>
          {S.toast ? (
            <button type="button" className="toast-x" aria-label="Close this message" onClick={untoast}>
              ×
            </button>
          ) : null}
        </div>
      </>
    );
  }
}
