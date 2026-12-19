import { errorText } from './words';
import { call } from './api';
import { S, toast } from './state';
import type { Method } from './api';

export function copyText(text: string, what: string): void {
  const ok = () => toast(what + ' copied');
  const old = () => {
    const t = document.createElement('textarea');
    t.value = text;
    t.style.position = 'fixed';
    t.style.opacity = '0';
    document.body.appendChild(t);
    t.select();
    let done = false;
    try {
      done = document.execCommand('copy');
    } catch (e) {}
    t.remove();
    done ? ok() : toast('Your browser blocked copying');
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, old);
  else old();
}

// copy something the server has to send first. Safari only allows copying when the text is promised at once.
export async function copyLater(get: () => Promise<string | null>, what: string): Promise<boolean> {
  if (navigator.clipboard && window.ClipboardItem && /^((?!chrome|android).)*safari/i.test(navigator.userAgent)) {
    try {
      let got = true;
      await navigator.clipboard.write([
        new ClipboardItem({
          'text/plain': get().then((t) => {
            if (t === null) {
              got = false;
              throw Error('none');
            }
            return new Blob([t], { type: 'text/plain' });
          }),
        }),
      ]);
      if (got) toast(what + ' copied');
      return got;
    } catch (e) {
      return false;
    }
  }
  const t = await get();
  if (t === null) return false;
  copyText(t, what);
  return true;
}

export function download(name: string, data: BlobPart): void {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type: 'application/octet-stream' }));
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  toast(name + ' downloaded');
}

export async function saveFrom(method: Method, path: string, body?: unknown): Promise<boolean> {
  try {
    const d = await call(method, path, body);
    download(d.name, d.blob || d.value);
    return true;
  } catch (e) {
    toast(errorText(e));
    return false;
  }
}

export function pickFile(accept: string): Promise<File | null> {
  return new Promise((ok) => {
    const i = document.createElement('input');
    i.type = 'file';
    i.accept = accept;
    i.onchange = () => ok(i.files![0] || null);
    i.click();
  });
}

export const form = (o: Record<string, string | Blob | null | undefined>): FormData => {
  const f = new FormData();
  Object.entries(o).forEach(([k, v]) => {
    if (v !== null && v !== undefined) f.append(k, v);
  });
  return f;
};

export function genPw(len = 24, sym = true) {
  const set_ = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789' + (sym ? '!#%+-=?@_' : ''),
    limit = 256 - (256 % set_.length);
  let o = '';
  while (o.length < len) {
    const b = crypto.getRandomValues(new Uint8Array(64));
    for (const x of b) if (x < limit && o.length < len) o += set_[x % set_.length];
  }
  return o;
}

// the left side of the sign-in pages: the admin's picture, or the usual characters
export const picVals = () => {
  const l = (S.pub && S.pub.look) || {},
    on = l.side === 'mine' && !!l.pic;
  return { pic: on, noPic: !on, picCss: on ? 'url("/look/pic?v=' + l.pic + '")' : 'none' };
};

export const PIC_TYPES = ['image/png', 'image/jpeg', 'image/webp'],
  kbText = (n: number): string => (n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB');
