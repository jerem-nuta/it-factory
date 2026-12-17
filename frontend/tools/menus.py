"""2.3: the menus of Administration and of the new Maintenance view, written into every page template.

Each page of frontend/pages carries its own copy of its menu. This script rewrites them from the lists below:
    python3 tools/menus.py        (from the frontend folder), then npm run build
"""

import pathlib
import re

PAGES = pathlib.Path(__file__).resolve().parent.parent / "pages"
TEAL, TEAL_LINE, RED, RED_LINE = "#0f3d3b", "#2f6e69", "#6d1218", "#93393f"
# 2.3c: the break-glass export, with how many things changed since the last file (the state's bgChanged)
BG = ('Break-glass export<sc-if value="{{ bgChanged }}"><span style="margin-left: auto; min-width: 26px; box-sizing: border-box; padding: 0 7px; border-radius: 8px; '
      'background: #f5b301; color: #2a1210; font-size: 14px; font-weight: 700; text-align: center" aria-label="{{ bgChanged }} changed since the last file">{{ bgChanged }}</span></sc-if>')
# The pages of the Maintenance view, in the order of its menu. 2.3: moved out of Administration, plus the new ones.
MAINT = [("Deployment", "Deployment and recovery"), ("MaintAdmins", "Maintenance admins"), ("Updates", "Updates"), ("Addons", "Add-ons"),
         ("Replication", "Replication"), ("Database", "Database"), ("BreakGlass", BG), ("Keys", "Keys"), ("Maintenance", "Maintenance mode"),
         ("Logs", "Logs")]  # 2.3b: Logs; 2.3c: BreakGlass; 2.4b: Keys
ICONS = {
    "Deployment": '<rect x="4" y="3" width="16" height="6" rx="1.6"/><rect x="4" y="15" width="16" height="6" rx="1.6"/><path d="M8 6h.01M8 18h.01M12 9v6"/>',
    "MaintAdmins": '<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "Database": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "Replication": '<rect x="3" y="4" width="8" height="12" rx="1.6"/><rect x="13" y="8" width="8" height="12" rx="1.6"/><path d="M7 19.5h4M11 19.5l-1.5-1.5M11 19.5l-1.5 1.5"/>',
    "Maintenance": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z"/>',
    "Updates": '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>',
    "Addons": '<path d="M9 3v4M15 3v4M6 7h12v4a6 6 0 0 1-12 0V7zM12 17v4"/>',
    "Logs": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "BreakGlass": '<circle cx="8" cy="15" r="4"/><path d="M10.9 12.1L20 3M16.5 6.5l3 3M14 9l2 2"/>',
    "Keys": '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L21 2M17 6l3 3M14.5 8.5l2 2"/><circle cx="7.5" cy="15.5" r="1.4"/>',
}
SVG = ('<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
       'stroke-linejoin="round" style="flex: none">{}</svg>')
A_STYLE = ("display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; border-radius: 12px; text-decoration: none; color: #ffffff; "
           "background: {bg}; font-weight: {fw}")
NAV = re.compile(r'<nav aria-label="(?:Administration|Maintenance)"[^>]*>.*?</nav>', re.S)
ITEM = re.compile(r'<a href="([^"]+)"([^>]*)>(<svg.*?</svg>)([^<]*)</a>', re.S)
EXISTING = {}  # href: (label, svg), read from the menu of Settings.html


def read_admin_items() -> list[tuple[str, str, str]]:
    """The entries of the menu of Administration, from Settings.html: (href, label, svg)."""
    t = (PAGES / "Settings.html").read_text()
    nav = NAV.search(t).group(0)
    items = [(h, lab.strip(), svg) for h, _attrs, svg, lab in ITEM.findall(nav)]
    for h, lab, svg in items:
        EXISTING[h] = (lab, svg)
    return items


def item(href: str, label: str, svg: str, cur: bool) -> str:
    """One entry of a menu."""
    style = A_STYLE.format(bg="rgba(255,255,255,0.16)" if cur else "transparent", fw=600 if cur else 500)
    now = ' aria-current="page"' if cur else ""
    return f'<a href="{href}"{now} style="{style}">{svg}{label}</a>'


def current(t: str) -> str:
    """The entry a page marks as the current one."""
    m = re.search(r'<a href="([^"]+)" aria-current="page"', NAV.search(t).group(0))
    return m.group(1) if m else ""


# 2.3: new pages of Administration, each after an existing entry
ADMIN_NEW = [("FirstStart", "First start", '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>', ""),  # 2.3b: first in the menu
             ("Dns", "DNS", '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/>', "NetAdmin"),
             # 2.3c: the map of the whole company
             ("Places", "Places and links", '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>', "Dns"),
             # 2.3c: Check what people paste, for any file
             ("CheckFile", "Check a file", '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 14l2 2 4-4"/>', "Places"),
             # 2.4c: the company's cloud providers and accounts
             ("Clouds", "Clouds", '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.1 9.1 4.5 4.5 0 0 0 7 18z"/>', "Places")]


# 2.4a: new pages of the main menu, each after an existing entry (the sample of 17 December: Security after the Dependency map)
MAIN_NEW = [("Security", "Security", '<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z"/>', "DepMap"),
            ("MyClouds", "My clouds", '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.1 9.1 4.5 4.5 0 0 0 7 18z"/>', "MySecrets")]  # 2.4c
MAIN_A = ("display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; border-radius: 12px; text-decoration: none; color: #b6c2cf; "
          "background: {bg}; font-weight: {fw}")
MAIN_NAV = re.compile(r'(<nav aria-label="Main"[^>]*>)(.*?)(</nav>)', re.S)


def main_nav(t: str, stem: str) -> str:
    """The main menu of a page of everyone, with the new pages of 2.4 after their entry (once)."""
    m = MAIN_NAV.search(t)
    if not m:
        return t
    body = m.group(2)
    for h, lab, icon, after in MAIN_NEW:
        if f'<a href="{h}"' in body or not (PAGES / f"{h}.html").exists():
            continue
        cur = h == stem
        style = MAIN_A.format(bg="rgba(255,255,255,0.16)" if cur else "transparent", fw=600 if cur else 500)
        link = f'<a href="{h}"' + (' aria-current="page"' if cur else "") + f' style="{style}">{SVG.format(icon)}{lab}</a>'
        k = body.find(f'<a href="{after}"')
        end = body.find("</a>", k) + len("</a>") if k >= 0 else len(body)
        body = body[:end] + "\n" + link + body[end:]
    return t[:m.start(2)] + body + t[m.end(2):]


def admin_nav(items, cur: str) -> str:
    """The menu of Administration, without the pages that moved to Maintenance, with the new pages of 2.3."""
    keep = [x for x in items if x[0] not in {h for h, _ in MAINT} | {h for h, *_ in ADMIN_NEW}]
    for h, lab, icon, after in ADMIN_NEW:
        if (PAGES / f"{h}.html").exists():
            i = 0 if not after else next((k + 1 for k, x in enumerate(keep) if x[0] == after), len(keep))
            keep.insert(i, (h, lab, SVG.format(icon)))
    body = "\n".join(item(h, lab, svg, h == cur) for h, lab, svg in keep)
    return f'<nav aria-label="Administration" style="display: flex; flex-direction: column; gap: 4px">\n{body}\n</nav>'


def maint_nav(cur: str) -> str:
    """The menu of Maintenance: its pages that exist."""
    body = "\n".join(item(h, lab, SVG.format(ICONS[h]) if h in ICONS else EXISTING[h][1], h == cur) for h, lab in MAINT if (PAGES / f"{h}.html").exists())
    return f'<nav aria-label="Maintenance" style="display: flex; flex-direction: column; gap: 4px">\n{body}\n</nav>'


FIRST = next(h for h, _ in MAINT if (PAGES / f"{h}.html").exists())  # where the link to the Maintenance view goes
SWITCH_MAINT = ('<sc-if value="{{ mvOn }}"><a href="' + FIRST + '" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #ffffff; '
                'text-decoration: none">' + SVG.format(ICONS["MaintAdmins"]) + 'Maintenance</a></sc-if>')
SWITCH_ADMIN = ('<sc-if value="{{ isAdmin }}"><a href="Settings" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #ffffff; '
                'text-decoration: none">' + SVG.format('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>') + 'Administration</a></sc-if>')
BACK = '<div style="margin-top: auto; display: flex; flex-direction: column; gap: 4px">\n'
USER_SWITCH = ('<sc-if value="{{ mvOn }}"><a href="' + FIRST + '" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #b6c2cf; '
               'text-decoration: none">' + SVG.format(ICONS["MaintAdmins"]) + 'Maintenance</a></sc-if>')


def strip_switches(t: str) -> str:
    """Take out the links between the views written by an earlier run (whatever page they went to)."""
    t = t.replace(SWITCH_ADMIN, "")
    return re.sub(r'<sc-if value="\{\{ mvOn \}\}"><a href="[A-Za-z]+" style="[^"]*">' + re.escape(SVG.format(ICONS["MaintAdmins"])) + r'Maintenance</a></sc-if>', "", t)


def main() -> None:
    """Rewrite the menus of every page."""
    items = read_admin_items()
    names = {h for h, _ in MAINT}
    changed = []
    for p in sorted(PAGES.glob("*.html")):
        t = p.read_text()
        before = t
        t = strip_switches(t)
        t = main_nav(t, p.stem)  # 2.4a: every page with the main menu (EditAccount has it without the switch to Administration)
        if NAV.search(t):  # a page of Administration or of Maintenance
            cur = current(t) or p.stem
            if p.stem in names:
                t = NAV.sub(lambda _, stem=p.stem: maint_nav(stem), t, count=1)
                t = t.replace(f"background: {RED}", f"background: {TEAL}", 1).replace(f"border-top: 1px solid {RED_LINE}", f"border-top: 1px solid {TEAL_LINE}")
                t = t.replace('<div style="font-size: 15px; font-weight: 400; letter-spacing: 0">Administration</div>',
                              '<div style="font-size: 15px; font-weight: 400; letter-spacing: 0">Maintenance</div>')
                t = t.replace("Admin area. Changes here apply to everyone.", "Maintenance area. Changes here apply to every server of IT Factory.")
                t = t.replace(BACK, BACK + SWITCH_ADMIN, 1)
            else:
                t = NAV.sub(lambda _, c=cur: admin_nav(items, c), t, count=1)
                t = t.replace(BACK, BACK + SWITCH_MAINT, 1)
        elif '<sc-if value="{{ isAdmin }}"><a href="Settings"' in t:  # a page of everyone: the Maintenance view under Administration
            i = t.index('<sc-if value="{{ isAdmin }}"><a href="Settings"')
            j = t.index("</sc-if>", i) + len("</sc-if>")
            t = t[:j] + USER_SWITCH + t[j:]
        if t != before:
            p.write_text(t)
            changed.append(p.name)
    print(f"{len(changed)} pages changed")


if __name__ == "__main__":
    main()
