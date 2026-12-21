import { S, set } from '../core/state';
import { go } from '../core/router';

// 2.6d: the page of everybody but the red team, while IT Factory is closed (sample 6). It never says why.
export function RedClosed({ at }: { at: string }) {
  const back = () => {
    set({ redShut: null, ready: false, redLogin: true });
    go('Login');
  };
  return (
    <div className="border-box row middle centered" style={{ minHeight: '100vh', padding: '24px', background: '#7a0b12' }}>
      <main className="border-box col gap-16 ink" style={{ width: '100%', maxWidth: '620px', background: '#ffffff', borderRadius: '22px', padding: '40px' }}>
        <div aria-hidden="true" style={{ height: '12px', borderRadius: '999px', background: 'repeating-linear-gradient(135deg,#d4111e 0 18px,#7a0b12 18px 36px)' }} />
        <h1 className="m-0 w-700" style={{ fontSize: '32px', color: '#7a0b12', letterSpacing: '-0.02em' }}>
          {S.app || 'IT Factory'} is closed
        </h1>
        <p className="m-0" style={{ fontSize: '18px' }}>
          The red team closed it{at ? ' at ' + at.slice(11, 16) : ''}. You were signed out. Nothing you entered is lost.
        </p>
        <p className="m-0 muted">It opens again when the red team says so. Until then, do not sign in elsewhere with the passwords of the vault. Your usual support knows.</p>
        <p className="m-0 fs-14 muted">
          A member of the red team?{' '}
          <a href="#Login" onClick={back} className="accent">
            Sign in again
          </a>
          , with your phone code.
        </p>
      </main>
    </div>
  );
}
