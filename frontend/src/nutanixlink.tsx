import { useState } from 'react';
import { call } from './core/api';
import { ALERT, GREEN, LOOK, day, why } from './core/library';
import { F } from './pages/Library';

// 2.7d (sample 14; Jerem, 24 December 2026, 09:33): "The load in the registry is done through a magic lînk provided by Nutanix". The link is a key: it is sent
// once to the server, which keeps it in memory for the time of the download, and this page forgets it as soon as it is sent.
interface Said {
  name: string;
  plain: string;
  until: string;
  product: string;
  version: string;
  kind: string;
  have: boolean;
  label: string;
  disk: string;
}

export function FromNutanix({ onDone }: { onDone: () => void }) {
  const [link, setLink] = useState(''),
    [said, setSaid] = useState<Said | null>(null),
    [version, setVersion] = useState(''),
    [sha, setSha] = useState(''),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [sent, setSent] = useState('');
  const read = async (text: string) => {
    setLink(text);
    setSaid(null);
    setErr('');
    setSent('');
    if (text.trim().length < 40) return;
    try {
      const r = await call('POST', '/api/library/nutanix/look', { form: { link: text } });
      setSaid(r);
      setVersion(r.version);
    } catch (e) {
      setErr(why(e));
    }
  };
  const go = async () => {
    setBusy(true);
    setErr('');
    try {
      await call('POST', '/api/library/nutanix', { form: { link, version, sha: sha.trim() } });
      setSent(said?.name || 'The file');
      setLink('');
      setSaid(null);
      setSha('');
      onDone();
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 980 }}>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        On the Nutanix portal, Downloads, copy the link of one file (the NKP bundle without internet, the program nkp, a node image). The server fetches the file itself: nothing to download on your
        PC.
      </p>
      <section className="card" aria-label="The link">
        <h2 className="h2">1. The link</h2>
        <F
          label="Link of the Nutanix portal"
          note="It is a key: anyone who has it can download the file until it ends. IT Factory keeps it in memory until the file is there, never in its database or in a log"
          wide
        >
          <input
            className="field mono"
            type="password"
            placeholder="https://download.nutanix.com/…"
            value={link}
            onChange={(e) => void read(e.target.value)}
            autoComplete="new-password"
            spellCheck={false}
            data-lpignore="true"
          />
        </F>
        {said ? (
          <ul className="col gap-8" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            <li>
              <b className="break">{said.name}</b> <span style={GREEN}>{said.label ? `${said.label}, ${said.kind}` : said.kind}</span>
            </li>
            <li className="muted">Only download.nutanix.com is called, over HTTPS, through the proxy of the library.{said.until ? ` The link works until ${day(said.until)}.` : ''}</li>
          </ul>
        ) : null}
        {said?.have ? (
          <p className="m-0" style={LOOK}>
            {said.name} is in the library already, or on its way.
          </p>
        ) : null}
        {said?.disk ? (
          <p className="m-0" style={LOOK}>
            {said.disk}
          </p>
        ) : null}
      </section>
      {said && !said.have ? (
        <section className="card" aria-label="What it is">
          <h2 className="h2">2. What it is</h2>
          <div className="row wrap gap-14">
            <F label="Version" note={said.version ? 'Read from its name' : 'Its name does not say it: for a node image, the NKP version it is made for'}>
              <input className="field" placeholder="2.19.0" value={version} onChange={(e) => setVersion(e.target.value)} />
            </F>
            <F label="SHA-256, from the same page of the portal" note="Compared when the file is there. Another one: nothing is kept" wide>
              <input className="field mono" value={sha} onChange={(e) => setSha(e.target.value)} spellCheck={false} />
            </F>
          </div>
          {sha.trim() ? null : <span className="muted fs-14">Without it the file is kept, and marked as not compared.</span>}
        </section>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {sent ? (
        <p className="m-0" role="status">
          <span style={GREEN}>Started</span> {sent} is coming: its progress is in Running tasks, and the file shows in the library. For an NKP bundle,{' '}
          <a href="#Library/images/load">load its images</a> when it is there.
        </p>
      ) : null}
      <div className="row wrap gap-10 middle">
        <button type="button" className="btn main" disabled={!said || said.have || !!said.disk || !version || busy} onClick={() => void go()}>
          {busy ? 'Starting…' : 'Fetch it'}
        </button>
        <a href="#Library" className="btn">
          Back to the library
        </a>
      </div>
    </div>
  );
}
