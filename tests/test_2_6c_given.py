"""2.6c: what a Prism Central gives by itself, and every version LCM lists.

Jerem, 20 December 2026, 21:46: "If we add a prism central and the clusters managed through it should go directly with the tag and environment
Nutanix, prism central, aos and so on. All the vms should go at least to a category vm and once the région is added and prism central added to
the région or ndb then it should be automaticly added to the région"; 21:48: "this category should be automatic if possible"; 21:55: "when you
scan it can you add all the versions listed automticaly like msp, fsm, flow, contrôler and what existe in lcm for pc as well as clusters".
"""

import copy

import test_1_9_prism as p19
import test_2_5d_ndb as n25
from conftest import audit
from itfactory import db
from itfactory.companymap import ALIEN_NAME
from itfactory.tables import Element

fake_prism, lab = p19.fake_prism, n25.lab  # the fixtures of 1.9 and 2.5d
LCM = "/api/lifecycle/v4.0/resources/entities"


def soft(model, version, cluster):
    return {"entityModel": model, "entityVersion": version, "entityType": "SOFTWARE", "clusterExtId": cluster, "locationInfo": {"locationType": "CLUSTER"}}


def with_lcm(*more):
    out = copy.deepcopy(p19.PRISM_CENTRAL)
    out[LCM]["data"] += list(more)
    out[LCM]["metadata"]["totalAvailableResults"] = len(out[LCM]["data"])
    return out


def read(admin, body=None):
    r = admin.put("/api/components/pc/prism", json=body or {"url": "https://pc01.lab.test:9440", "acc": p19.account(admin), "env": "", "on": True})
    assert r.status_code == 200 and r.json()["ok"], r.text
    return r.json()


def test_every_software_lcm_lists_is_a_version(admin, user, fake_prism):
    p19.lab()
    fake_prism["now"] = with_lcm(soft("MSP", "2.4.4", p19.PC_ID), soft("Flow Network Security PC", "4.1.0", p19.PC_ID), soft("FSM", "4.6.1", p19.PC_ID),
                                 soft("Cluster Maintenance Utilities", "2.0.3", p19.ANNA_ID), soft("Flow Network Security", "4.1.0", p19.ANNA_ID),
                                 soft("<script>x</script> Ünïcode tool", "1.0", p19.ANNA_ID), soft("Empty", "", p19.ANNA_ID))
    body = {"url": "https://pc01.lab.test:9440", "acc": p19.account(admin), "env": "", "on": True}
    read(admin, body)
    assert p19.vers(admin, "pc") == {"Prism Central": "pc.2024.3.1", "NCC": "5.1.0", "MSP": "2.4.4", "Flow Network Security PC": "4.1.0", "FSM": "4.6.1"}
    assert p19.vers(admin, "anna") == {"AOS": "7.0.1", "NCC": "5.1.0", "AHV": "10.0.1", "Foundation": "5.7", "Cluster Maintenance Utilities": "2.0.3",
                                       "Flow Network Security": "4.1.0", "script x script n code tool": "1.0"}  # only the letters a version list takes
    assert p19.vers(user, "anna")["Flow Network Security"] == "4.1.0"  # everyone sees them, as the others
    assert "pc01: MSP 2.4.4" in "\n".join(audit()) or "MSP 2.4.4" in "\n".join(audit())

    # LCM no longer lists FSM and the utilities: they go, and it is said; one typed by an admin stays
    anna = p19.comp(admin, "anna")
    vers = [x for x in anna["meta"]["vers"] if x["product"] != "Flow Network Security"] + [{"product": "Flow Network Security", "version": "4.0.9"}]
    r = admin.put("/api/components/anna", json={**{k: anna[k] for k in ("name", "kind", "desc", "env", "fqdns", "ips", "restricted", "all", "access")},
                                                 "part": "", "deps": [], "groups": [], "net": [], "vers": vers})
    assert r.status_code == 200, r.text
    fake_prism["now"] = with_lcm(soft("MSP", "2.4.5", p19.PC_ID), soft("Flow Network Security PC", "4.1.0", p19.PC_ID))
    lines = admin.post("/api/components/pc/prism/read").json()["lines"]
    assert any("FSM gone from LCM" in x for x in lines) and any("Cluster Maintenance Utilities gone from LCM" in x for x in lines), lines
    assert p19.vers(admin, "pc") == {"Prism Central": "pc.2024.3.1", "NCC": "5.1.0", "MSP": "2.4.5", "Flow Network Security PC": "4.1.0"}
    assert p19.vers(admin, "anna")["Flow Network Security"] == "4.0.9" and "Cluster Maintenance Utilities" not in p19.vers(admin, "anna")

    # LCM not answering: nothing goes
    fake_prism["now"] = {k: v for k, v in with_lcm().items() if k != LCM}
    admin.post("/api/components/pc/prism/read")
    assert p19.vers(admin, "pc")["MSP"] == "2.4.5"


def test_the_environment_of_a_prism_central_goes_to_its_clusters(admin, fake_prism):
    p19.lab()
    with db.session() as s:
        s.get(Element, "pc").env = "Production"
        s.add(Element(id="carl", name="carl", kind="AHV cluster", env="Lab", meta={"pc": "pc"}))
        s.commit()
    out = read(admin)
    assert any("Environment Production given to anna" in x for x in out["lines"]) or "Environment Production given to anna" in "\n".join(audit())
    env = {x["id"]: x["env"] for x in admin.state()["elements"]}
    assert env["anna"] == env["n1"] == env["cvm1"] == "Production" and env["carl"] == "Lab"  # one typed stays

    # changed on the Prism Central: what it gave follows at once, what was typed does not
    pc = p19.comp(admin, "pc")
    r = admin.put("/api/components/pc", json={**{k: pc[k] for k in ("name", "kind", "desc", "fqdns", "ips", "restricted", "all", "access")},
                                               "env": "Staging", "part": "", "deps": [], "groups": [], "net": [], "vers": pc["meta"]["vers"]})
    assert r.status_code == 200, r.text
    env = {x["id"]: x["env"] for x in admin.state()["elements"]}
    assert env["anna"] == env["n1"] == "Staging" and env["carl"] == "Lab"
    assert "Environment given pc01 Staging to anna" in "\n".join(audit())

    # typed by an admin on the cluster: its own from now on
    anna = p19.comp(admin, "anna")
    r = admin.put("/api/components/anna", json={**{k: anna[k] for k in ("name", "kind", "desc", "fqdns", "ips", "restricted", "all", "access")},
                                                 "env": "Lab", "part": "", "deps": [], "groups": [], "net": [], "vers": anna["meta"]["vers"]})
    assert r.status_code == 200, r.text
    assert "envBy" not in p19.comp(admin, "anna")["meta"]
    assert admin.post("/api/components/pc/prism/read").json()["ok"]
    assert p19.comp(admin, "anna")["env"] == "Lab"


def where(b, name):
    return next(x["where"] for x in b.get("/api/map/find", params={"q": name}).json()["hits"] if x["name"] == name)


def test_an_ndb_and_what_it_deployed_are_in_the_region_of_their_prism_central(lab, admin):
    site = where(admin, "anna")
    assert site and site != ALIEN_NAME
    assert where(admin, "ndb-1") == where(admin, "orders") == where(admin, "HRPRD") == site
    # a database known nowhere (no DB server): where its NDB is
    assert where(admin, "nowhere") == site


def test_the_categories_given_by_themselves(admin):
    def add(name, kind, **kw):
        r = admin.post("/api/components", json={"name": name, "kind": kind, "desc": "", "env": "", "fqdns": [], "ips": [], "deps": [], "groups": [], "net": [], "vers": [], **kw})
        assert r.status_code == 200, r.text
        return r.json()["id"]

    ids = {n: add(n, k) for n, k in (("pc-a", "Prism Central"), ("vm-a", "VM"), ("nc-a", "Nutanix Central"), ("fsc-a", "Security Central"), ("ndb-a", "Database service"))}
    tags = {x["name"]: x["meta"].get("tags") for x in admin.state()["elements"] if x["id"] in ids.values()}
    assert tags == {"pc-a": ["Nutanix", "Prism Central"], "vm-a": ["VM"], "nc-a": ["Nutanix"], "fsc-a": ["Nutanix"], "ndb-a": ["Nutanix"]}
    cat = admin.state()["names"]["cat"]
    assert cat["map"]["VM"] == "Infrastructure" and cat["map"]["Prism Central"] == "Platforms"
    assert "Security Central" in admin.state()["names"]["type"]["items"]
