import { under } from '../models';
import { COMMAS, Values } from '../values';
import { call } from './api';
import { S, me, set, toast } from './state';
import type { ApiEnv, ApiForm } from './answers';
import type { ChangeEvent } from 'react';

// ---------- API forms
// the actions of a model are read once, when a page needs them
export const modelOf = (id: string) => S.models.find((m) => m.id === id),
  opsOf = (id: string) => {
    const m = modelOf(id),
      k = m && S.ops[id];
    return k && k.ver === m.ver ? k.ops : null;
  },
  opOf = (f: any) => (opsOf(f.model) || []).find((o: any) => o.id === f.op);

export const needOps = (id: string) => {
  const m = modelOf(id);
  if (!m || opsOf(id) || S.ops['?' + id]) return;
  S.ops['?' + id] = true;
  call('GET', `/api/models/${id}`).then(
    (d: any) => {
      delete S.ops['?' + id];
      S.ops[id] = { ver: d.ver, ops: d.ops };
      set({});
    },
    (e: any) => {
      delete S.ops['?' + id];
      toast(e.message);
    },
  );
};

export const loginOf = (id: string) => {
  const n = (modelOf(id) || { name: '' }).name;
  return /proxmox/i.test(n) ? 'pve' : /harbor/i.test(n) ? 'short' : 'full';
};

export const sees = (x: ApiEnv) => x.shared || x.owner === me() || S.role === 'Admin',
  owns = (x: ApiForm | ApiEnv) => x.owner === me() || S.role === 'Admin';

export const httpsOk = (u: string): boolean => {
  try {
    const x = new URL(u);
    return x.protocol === 'https:' && !!x.hostname && !x.username && !x.password && x.pathname === '/' && !x.search && !x.hash;
  } catch (e) {
    return false;
  }
};

export const urlErrText = (u: string): string =>
  !u.trim() || 'https://'.startsWith(u.trim()) || httpsOk(u.trim())
    ? ''
    : /^http:/i.test(u.trim())
      ? 'Use https, so your password is encrypted on the network.'
      : /^https:\/\/.*@/i.test(u)
        ? 'Do not put a user name in the address.'
        : 'Enter the start of the address only, such as https://pc.myhomelab.local:9440.';

// 2.5c: a field that takes a list: a box for each value. It is kept as it always was, the values separated by commas
export const apiList = (id: string, name: string, value: any, put: any) => (
  <Values id={id} one={name + ', value'} many={name} add={'Add a value to ' + name} list={String(value || '').split(',')} onList={(l: any) => put(l.join(', '))} cut={COMMAS} most={60} look="user" />
);

// turns saved fields into inputs
export const optsOf = (f: any) =>
  (f.enum || (f.type === 'bool' ? ['true', 'false'] : [])).map((v: any, i: number) => ({
    v,
    t: f.names ? f.names[i] : f.type === 'bool' ? (v === 'true' ? 'Yes' : 'No') : v,
  }));

export const given = (x: any, f: any, vals: any) => {
  const v = x.mode === 'fixed' ? x.value : vals[f.id];
  return v === true || (typeof v === 'string' && v.trim() !== '');
};

// a field that only exists for one type of object
export const applies = (form: any, f: any, vals: any) => {
  if (!f.when) return true;
  const x = form.find((y: any) => y.id === f.when.id);
  return !!x && (x.mode === 'fixed' ? x.value : vals[x.id]) === f.when.is;
};

export function badValue(f: any, v: any) {
  const t = String(v === undefined ? '' : v).trim();
  if (!t || f.type === 'bool') return '';
  if (f.type === 'number')
    return !/^-?\d+(\.\d+)?$/.test(t) || (f.int && t.includes('.'))
      ? 'Enter a number.'
      : f.min !== undefined && +t < f.min
        ? 'The smallest value is ' + f.min + '.'
        : f.max !== undefined && +t > f.max
          ? 'The largest value is ' + f.max + '.'
          : '';
  if (f.maxLength && t.length > f.maxLength) return 'Use at most ' + f.maxLength + ' characters.';
  if (f.pattern) {
    try {
      if (!new RegExp(f.pattern).test(t)) return /\{8\}.*\{4\}.*\{12\}/.test(f.pattern) ? 'Enter an ID, such as 1a2b3c4d-1111-2222-3333-444455556666.' : 'This is not in the expected format.';
    } catch (e) {}
  }
  return '';
}

export function inputs(form: any, op: any, vals: any, put: any, pre: string) {
  return form
    .filter((x: any) => x.mode === 'ask')
    .map((x: any) => {
      const f = op.fields.find((y: any) => y.id === x.id);
      if (!f || !applies(form, f, vals)) return null;
      const v = vals[f.id];
      const must =
        f.required ||
        (!!f.nf &&
          form.some((y: any) => {
            const g = op.fields.find((z: any) => z.id === y.id);
            return g && g !== f && under(g.key, f.nf) && applies(form, g, vals) && given(y, g, vals);
          }));
      return {
        hid: pre + f.id.replace(/[^a-z0-9]/gi, '-'),
        label: x.label || f.label,
        star: must ? '' : ', optional',
        desc: f.desc.length > 120 ? f.desc.slice(0, 117) + '…' : f.desc,
        isBool: f.type === 'bool',
        isBox: f.type !== 'bool',
        isEnum: f.type === 'enum',
        isText: !['bool', 'enum', 'list'].includes(f.type),
        listBox: f.type === 'list' ? apiList(pre + f.id.replace(/[^a-z0-9]/gi, '-'), x.label || f.label, v, (t: any) => put(f.id, t)) : null,
        itype: f.secret ? 'password' : 'text',
        enums: optsOf(f),
        val: f.type === 'bool' ? v === true : v === undefined ? '' : v,
        on: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => put(f.id, e.target.value),
        onCheck: (e: ChangeEvent<HTMLInputElement>) => put(f.id, e.target.checked),
        err: badValue(f, v),
        need: must && f.type !== 'bool' && !String(v === undefined ? '' : v).trim(),
      };
    })
    .filter(Boolean);
}
