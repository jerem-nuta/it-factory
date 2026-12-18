"""2.3: the menus of Administration and of the new Maintenance view, written into every page template. 2.5a: Administration in groups.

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


def item(href: str, label: str, svg: str, cur: bool) -> str:
    """One entry of a menu."""
    style = A_STYLE.format(bg="rgba(255,255,255,0.16)" if cur else "transparent", fw=600 if cur else 500)
    now = ' aria-current="page"' if cur else ""
    return f'<a href="{href}"{now} style="{style}">{svg}{label}</a>'


def current(t: str) -> str:
    """The entry a page marks as the current one."""
    m = re.search(r'<a href="([^"]+)" aria-current="page"', NAV.search(t).group(0))
    return m.group(1) if m else ""


# Every page of the menu of Administration: its name and its icon. Their place is in GROUPS, below.
ADMIN = {
    "FirstStart": ("First start", '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>'),
    "Operations": ("IT operations", '<path d="M3.5 6l1.6 1.6L8 4.7M3.5 12.2l1.6 1.6L8 10.9M3.5 18.4L5.1 20 8 17.1"/><path d="M12 6.4h8.5M12 12.5h8.5M12 18.6h8.5"/>'),
    "Settings": ("Directories", '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01"/>'),
    "Groups": ("Groups and rights", '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 2.8-6 6.5-6s6.5 2 6.5 6M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.5c2.2.8 3.5 2.6 3.5 5.5"/>'),
    "Teams": ("Teams", '<circle cx="12" cy="7" r="3"/><circle cx="5" cy="10" r="2.2"/><circle cx="19" cy="10" r="2.2"/>'
              '<path d="M6.5 20c0-3.3 2.2-6 5.5-6s5.5 2.7 5.5 6M2 18c0-2.3 1.2-3.8 3-4M22 18c0-2.3-1.2-3.8-3-4"/>'),
    "CertAdmin": ("Certificates", '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M7 8h6M7 11.5h4"/><circle cx="16" cy="14.5" r="3"/><path d="M14.5 17v4l1.5-1 1.5 1v-4"/>'),
    "CompAdmin": ("Components", '<rect x="3" y="4" width="7" height="6" rx="1.6"/><rect x="14" y="14" width="7" height="6" rx="1.6"/><path d="M10 7h4.5a3 3 0 0 1 3 3v4M6.5 10v7.5h4.5"/>'),
    "Types": ("Component types", '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/>'
              '<rect x="3" y="14" width="7" height="7" rx="1.5"/><path d="M17.5 14v7M14 17.5h7"/>'),
    "NetAdmin": ("Network", '<rect x="9" y="3" width="6" height="5" rx="1.2"/><rect x="3" y="16" width="6" height="5" rx="1.2"/>'
                 '<rect x="15" y="16" width="6" height="5" rx="1.2"/><path d="M12 8v4M6 16v-4h12v4"/>'),
    "Dns": ("DNS", '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/>'),
    "Places": ("Places and links", '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>'),
    "Clouds": ("Clouds", '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.1 9.1 4.5 4.5 0 0 0 7 18z"/>'),
    "Vpcs": ("VPCs and overlay", '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 8h3v3H8zM13 13h3v3h-3zM11 9.5h3.5V13"/>'),
    "Licences": ("Licences", '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 10h6M7 14h4"/><circle cx="16.5" cy="13.5" r="1.8"/>'),
    "ClusterDeploy": ("Cluster deployment", '<rect x="3" y="3" width="18" height="5" rx="1.5"/><rect x="3" y="10" width="18" height="5" rx="1.5"/><path d="M12 17v4M8 21h8M7 5.5h.01M7 12.5h.01"/>'),
    "DemandForms": ("IT demand forms", '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h4M7 13h10M7 17h6M14 7.5h3v3h-3z"/>'),
    "Categories": ("Categories", '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.3"/>'),
    "Export": ("Export", '<path d="M12 4v11M7 10.5l5 5 5-5M4 20h16"/>'),
    "Monitoring": ("Logs and monitoring", '<path d="M3 12h4l3-7 4 14 3-7h4"/>'),
    "General": ("General settings", '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>'),
    "Activity": ("Activity", '<path d="M4 6h16M4 12h10M4 18h13"/>'),
}


# 2.4a: new pages of the main menu, each after an existing entry (the sample of 17 December: Security after the Dependency map)
MAIN_NEW = [("Security", "Security", '<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z"/>', "DepMap"),
            ("MyClouds", "My clouds", '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.1 9.1 4.5 4.5 0 0 0 7 18z"/>', "MySecrets"),  # 2.4c
            # 2.5a (Jerem, 18 December 15:37: "check a file is for all the users"): it was in Administration
            ("CheckFile", "Check a file", '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 14l2 2 4-4"/>', "ApiForms")]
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


# 2.5a: the menu of Administration in groups (Jerem, 18 December 11:00: "it starts to bit too much entry in administration"): the pages
# that go together open under one line. The group of the page you are on is open; opening one closes the others (details with one name).
# A page that has no entry of its own (a form opened from a list) belongs to the group of its list.
GROUPS = [("FirstStart",), ("Operations",), ("People", ["Settings", "Groups", "Teams"], "Groups"),
          ("Infrastructure", ["CompAdmin", "Types", "Categories", "Places", "Clouds", "ClusterDeploy", "Licences"], "CompAdmin"),
          ("Network", ["NetAdmin", "Dns", "Vpcs"], "NetAdmin"), ("CertAdmin",), ("DemandForms",),
          ("Settings", ["General", "Export", "Monitoring"], "General"), ("Activity",)]
SAID = {"NetAdmin": "Subnets and VLANs"}  # its name under Network
BADGE = {"Operations": ("opsN", "to approve"), "CertAdmin": ("waiting", "waiting")}  # 2.5a: the changes to approve; the certificate requests (1.0)


def badge(value: str, words: str) -> str:
    """A number at the right of an entry, when there is one."""
    return (f'<sc-if value="{{{{ {value} }}}}"><span style="margin-left: auto; min-width: 26px; box-sizing: border-box; padding: 0 7px; border-radius: 8px; background: #f5b301; color: #2a1210; '
            f'font-size: 14px; font-weight: 700; text-align: center" aria-label="{{{{ {value} }}}} {words}">{{{{ {value} }}}}</span></sc-if>')


OPS_N = badge(*BADGE["Operations"])
DR_N = badge("drN", "waiting for an admin")  # 2.5c: the requests of Disaster recovery, in the main menu
RECOVERY = re.compile(r'(<a href="Recovery"[^>]*>(?:<svg.*?</svg>)Disaster recovery)(?:<sc-if value="\{\{ drN \}\}">.*?</sc-if>)?(</a>)', re.S)
CHEVRON = ('<svg class="chev" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
           'stroke-linejoin="round" style="flex: none; margin-left: auto"><path d="M9 6l6 6-6 6"/></svg>')
SUB = "display: flex; align-items: center; min-height: 40px; padding: 0 12px; border-radius: 10px; text-decoration: none; color: #ffffff; background: {bg}; font-size: 15px; font-weight: {fw}"


def admin_nav(cur: str) -> str:
    """The menu of Administration, in the groups of 2.5a."""
    keep = {h: (lab, SVG.format(icon)) for h, (lab, icon) in ADMIN.items()}
    grouped = [h for g in GROUPS for h in (g[1] if len(g) == 3 else [g[0]])]
    if sorted(grouped) != sorted(keep):
        raise ValueError(f"A page of Administration has no group: {set(keep) ^ set(grouped)}")
    out = []
    for g in GROUPS:
        if len(g) == 1:
            h = g[0]
            out.append(item(h, keep[h][0] + (badge(*BADGE[h]) if h in BADGE else ""), keep[h][1], h == cur))
            continue
        name, pages, icon = g
        on = cur in pages
        look = {h: SUB.format(bg="rgba(255,255,255,0.16)" if h == cur else "transparent", fw=600 if h == cur else 500) for h in pages}
        rows = "\n".join(f'<a href="{h}"' + (' aria-current="page"' if h == cur else "") + f' style="{look[h]}">{SAID.get(h, keep[h][0])}</a>' for h in pages)
        out.append(f'<details class="grp" name="administration"{" open" if on else ""}><summary '
                   'style="display: flex; align-items: center; gap: 12px; min-height: 46px; box-sizing: border-box; padding: 0 12px 0 14px; '
                   f'border-radius: 12px; color: #ffffff; font-weight: {600 if on else 500}; cursor: pointer">{keep[icon][1]}{name}{CHEVRON}</summary>'
                   f'<div style="display: flex; flex-direction: column; gap: 2px; margin: 0 0 6px 23px; padding-left: 8px; border-left: 2px solid {RED_LINE}">\n{rows}\n</div></details>')
    return '<nav aria-label="Administration" style="display: flex; flex-direction: column; gap: 4px">\n' + "\n".join(out) + "\n</nav>"


def maint_nav(cur: str) -> str:
    """The menu of Maintenance: its pages that exist."""
    body = "\n".join(item(h, lab, SVG.format(ICONS[h]), h == cur) for h, lab in MAINT if (PAGES / f"{h}.html").exists())
    return f'<nav aria-label="Maintenance" style="display: flex; flex-direction: column; gap: 4px">\n{body}\n</nav>'


FIRST = next(h for h, _ in MAINT if (PAGES / f"{h}.html").exists())  # where the link to the Maintenance view goes
SWITCH_MAINT = ('<sc-if value="{{ mvOn }}"><a href="' + FIRST + '" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #ffffff; '
                'text-decoration: none">' + SVG.format(ICONS["MaintAdmins"]) + 'Maintenance</a></sc-if>')
SWITCH_ADMIN = ('<sc-if value="{{ isAdmin }}"><a href="Settings" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #ffffff; '
                'text-decoration: none">' + SVG.format('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>') + 'Administration</a></sc-if>')
ADMINISTRATION = re.compile(r'(<a href="Settings"[^>]*>(?:<svg.*?</svg>)Administration)(?:<sc-if value="\{\{ opsN \}\}">.*?</sc-if>)?(</a></sc-if>)', re.S)
BACK = '<div style="margin-top: auto; display: flex; flex-direction: column; gap: 4px">\n'
USER_SWITCH = ('<sc-if value="{{ mvOn }}"><a href="' + FIRST + '" style="display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 0 14px; color: #b6c2cf; '
               'text-decoration: none">' + SVG.format(ICONS["MaintAdmins"]) + 'Maintenance</a></sc-if>')


def strip_switches(t: str) -> str:
    """Take out the links between the views written by an earlier run (whatever page they went to)."""
    t = ADMINISTRATION.sub(lambda m: m[1] + m[2], t).replace(SWITCH_ADMIN, "")
    return re.sub(r'<sc-if value="\{\{ mvOn \}\}"><a href="[A-Za-z]+" style="[^"]*">' + re.escape(SVG.format(ICONS["MaintAdmins"])) + r'Maintenance</a></sc-if>', "", t)


def main() -> None:
    """Rewrite the menus of every page."""
    names = {h for h, _ in MAINT}
    changed = []
    for p in sorted(PAGES.glob("*.html")):
        t = p.read_text()
        before = t
        t = strip_switches(t)
        t = main_nav(t, p.stem)  # 2.4a: every page with the main menu (EditAccount has it without the switch to Administration)
        t = RECOVERY.sub(lambda m: m[1] + DR_N + m[2], t)  # 2.5c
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
                t = NAV.sub(lambda _, c=cur: admin_nav(c), t, count=1)
                t = t.replace(BACK, BACK + SWITCH_MAINT, 1)
        elif '<sc-if value="{{ isAdmin }}"><a href="Settings"' in t:  # a page of everyone: the Maintenance view under Administration
            i = t.index('<sc-if value="{{ isAdmin }}"><a href="Settings"')
            j = t.index("</sc-if>", i) + len("</sc-if>")
            t = t[:j] + USER_SWITCH + t[j:]
        t = ADMINISTRATION.sub(lambda m: m[1] + OPS_N + m[2], t)  # 2.5a: the changes to approve show on the way to Administration too
        if t != before:
            p.write_text(t)
            changed.append(p.name)
    print(f"{len(changed)} pages changed")


if __name__ == "__main__":
    main()
