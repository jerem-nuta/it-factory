// The interface of IT Factory. The server decides everything: what is hidden here is refused there too.
import { createRoot } from 'react-dom/client';
import { App } from './app/App';

// 2.6f (Jerem, 22 December 2026, 07:09, a video: Certificates went dark when he clicked in a field): an error no page caught, or one made by a
// browser extension that writes into the page (a password manager in a field), never leaves an empty screen: the app is drawn again, twice at most
// in 10 seconds, then it says so.
const el = document.getElementById('app')!;
let tries = 0,
  last = 0;
const root = createRoot(el, {
  onUncaughtError: (e) => {
    console.error('IT Factory', e);
    const now = Date.now();
    tries = now - last < 10_000 ? tries + 1 : 1;
    last = now;
    setTimeout(() =>
      root.render(
        tries <= 2 ? (
          <App key={now} />
        ) : (
          <div className="wait" role="alert">
            <p style={{ maxWidth: 520, margin: '0 24px', padding: '24px 28px', borderRadius: 16, background: '#ffffff', color: '#1f2430' }}>
              IT Factory stopped in this tab: {e instanceof Error ? e.message : String(e)}{' '}
              <button type="button" className="btn dark" onClick={() => location.reload()}>
                Reload
              </button>
            </p>
          </div>
        ),
      ),
    );
  },
});
root.render(<App />);
