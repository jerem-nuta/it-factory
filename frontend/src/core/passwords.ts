// ---------- AD passwords (2.2): the checks people see as they type; AD has the last word
export function newPwRules(n1: string, n2: string, user: string, old: string, rules?: { len?: number; complex?: boolean } | null): { t: string; mark: string; c: string }[] {
  const kinds = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((r) => r.test(n1)).length,
    login = (user || '').toLowerCase().replace(/^.*\\/, '').replace(/@.*$/, ''),
    len = (rules && rules.len) || 0,
    out: [string, boolean][] = [];
  if (len) out.push(['At least ' + len + ' characters', n1.length >= len]);
  if (!rules || rules.complex) out.push(['3 kinds of: small letters, capitals, digits, symbols', kinds >= 3]);
  if (login && (!rules || rules.complex)) out.push(['Not your name (' + login + ')', !!n1 && !n1.toLowerCase().includes(login)]);
  out.push(['Not your current password', !!n1 && n1 !== old]);
  out.push(['The same twice', !!n1 && n1 === n2]);
  return out.map(([t, ok]) => ({ t, mark: ok ? '✓' : '·', c: ok ? '#14532d' : '#55607f' }));
}
