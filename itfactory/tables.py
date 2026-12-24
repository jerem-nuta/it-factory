"""Database tables. Everything secret is in a column named "secret" and is encrypted."""

import datetime as dt
import secrets

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB as Json
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .sealed import Name, Names, Sealed


def new_id() -> str:
    return secrets.token_hex(8)


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Base(DeclarativeBase):
    pass


Id = lambda: mapped_column(String(32), primary_key=True, default=new_id)  # noqa: E731
When = lambda: mapped_column(DateTime(timezone=True), default=now)  # noqa: E731


class Setting(Base):
    __tablename__ = "setting"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(Json, default=dict)
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)


# ---------- people

class Directory(Base):
    __tablename__ = "directory"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(120), unique=True)
    type: Mapped[str] = mapped_column(String(20))  # Active Directory, LDAP, SAML, OpenID Connect
    on: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict] = mapped_column(Json, default=dict)
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)
    created: Mapped[dt.datetime] = When()


class GroupRight(Base):
    __tablename__ = "group_right"
    dir_id: Mapped[str] = mapped_column(ForeignKey("directory.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(256), primary_key=True)
    right: Mapped[str] = mapped_column(String(10))  # Admin or User


class Person(Base):
    """Someone who signed in at least once. The id is login@directory."""
    __tablename__ = "person"
    id: Mapped[str] = mapped_column(Name(), primary_key=True)
    name: Mapped[str] = mapped_column(Sealed("person.name"), default="")
    dir_id: Mapped[str] = mapped_column(String(32), default="")
    last_seen: Mapped[dt.datetime] = When()
    prefs: Mapped[dict] = mapped_column(Json, default=dict)  # choices of this person, such as the view of the projects
    role: Mapped[str] = mapped_column(String(8), default="")  # 2.5a: what they were at their last sign-in (Admin, User...): who can approve in IT operations


class Session(Base):
    __tablename__ = "session"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)  # only a hash of the cookie
    person: Mapped[str] = mapped_column(Name())
    name: Mapped[str] = mapped_column(Sealed("session.name"), default="")
    dir_id: Mapped[str] = mapped_column(String(32), default="")
    groups: Mapped[list] = mapped_column(Json, default=list)  # "dir_id|group"
    created: Mapped[dt.datetime] = When()
    used: Mapped[dt.datetime] = When()
    code: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))  # 2.3: this sign-in passed a phone code


class LoginAttempt(Base):
    __tablename__ = "login_attempt"
    id: Mapped[str] = Id()
    key: Mapped[str] = mapped_column(Name(), index=True)
    at: Mapped[dt.datetime] = When()


class SsoState(Base):
    __tablename__ = "sso_state"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dir_id: Mapped[str] = mapped_column(String(32))
    data: Mapped[dict] = mapped_column(Json, default=dict)
    at: Mapped[dt.datetime] = When()


class Audit(Base):
    __tablename__ = "audit"
    __table_args__ = (Index("audit_words", "words", postgresql_using="gin"),)
    id: Mapped[str] = Id()
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    who: Mapped[str] = mapped_column(Name(), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(Sealed("audit.target"), default="")
    detail: Mapped[str] = mapped_column(Sealed("audit.detail"), default="")
    words: Mapped[list] = mapped_column(ARRAY(Text), default=list)  # keyed fingerprints of every word, for the search; see crypto.Box.words


# ---------- vault

class Server(Base):
    __tablename__ = "server"
    id: Mapped[str] = Id()
    f: Mapped[str] = mapped_column(String(253), unique=True)  # FQDN
    ip: Mapped[str] = mapped_column(String(200), default="")
    env: Mapped[str] = mapped_column(String(40))
    cats: Mapped[list] = mapped_column(Json, default=list)


class Account(Base):
    __tablename__ = "account"
    __table_args__ = (UniqueConstraint("name", "use", name="uq_account_name_use"),)
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(Name())  # the user name: IT Factory signs in with it alone
    use: Mapped[str] = mapped_column(String(120), default="", server_default="")  # 2.6h: what it opens (accfor.py), such as "Prism Central pc-1"
    descr: Mapped[str] = mapped_column(String(300), default="")
    cats: Mapped[list] = mapped_column(Json, default=list)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    pw_mode: Mapped[str] = mapped_column(String(3), default="one")  # one or env
    public_key: Mapped[str] = mapped_column(Text, default="")
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)  # SSH private key
    teams: Mapped[list] = mapped_column(Json, default=list)  # team ids that see it; empty: everyone (unless restricted)
    approval: Mapped[dict | None] = mapped_column(Json)  # {"by": team id or "" for admins, "max": hours, "free": [team ids that do not ask, 2.7a]}; None: no approval
    seen_note: Mapped[str] = mapped_column(Sealed("account.seen_note"), default="")  # "X saw this password on ...": until it is changed
    # 2.2, rotation in AD: {"on", "every", "day", "from", "to", "seen", "mode", "dn", "b", "used": [...], "runs": [...], "next"}; no secret
    rotate: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    pending: Mapped[str | None] = mapped_column(Sealed("account.pending"))  # 2.2: a new password during a rotation, until AD and the applications have it

    @property
    def label(self) -> str:
        """The account as people read it: its user name, and what it opens."""
        return f"{self.name} · {self.use}" if self.use else self.name


class AccountPassword(Base):
    __tablename__ = "account_password"
    account_id: Mapped[str] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), primary_key=True)
    env: Mapped[str] = mapped_column(String(40), primary_key=True)  # empty: same password everywhere
    secret: Mapped[bytes] = mapped_column(LargeBinary)
    changed: Mapped[dt.datetime] = When()


class AccountServer(Base):
    __tablename__ = "account_server"
    account_id: Mapped[str] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("server.id", ondelete="CASCADE"), primary_key=True)


class AccountPlace(Base):
    """2.7a: where else an account shows: on a component (an application, a database...) or on a whole environment. It gives no right: those stay on the account."""
    __tablename__ = "account_place"
    __table_args__ = (UniqueConstraint("account_id", "element_id", "env", name="uq_account_place"),)
    id: Mapped[str] = Id()
    account_id: Mapped[str] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), index=True)
    element_id: Mapped[str | None] = mapped_column(ForeignKey("element.id", ondelete="CASCADE"), index=True)
    env: Mapped[str] = mapped_column(String(40), default="", server_default="")


class PersonalSecret(Base):
    __tablename__ = "personal_secret"
    id: Mapped[str] = Id()
    owner: Mapped[str] = mapped_column(Name(), index=True)
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(30))
    public: Mapped[str] = mapped_column(Text, default="")
    secret: Mapped[bytes] = mapped_column(LargeBinary)
    key_of: Mapped[str | None] = mapped_column(String(32))  # certificate request this key belongs to
    added: Mapped[dt.datetime] = When()
    expires: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # 2.4c: the nearest expiry of what it holds (a kubeconfig)


# ---------- certificates

class CertRequest(Base):
    __tablename__ = "cert_request"
    id: Mapped[str] = Id()
    who: Mapped[str] = mapped_column(Name())
    type: Mapped[str] = mapped_column(String(10))  # server or app
    name: Mapped[str] = mapped_column(String(253))
    aliases: Mapped[list] = mapped_column(Json, default=list)
    ips: Mapped[list] = mapped_column(Json, default=list)
    kind: Mapped[str] = mapped_column(String(10))  # Linux, Windows, Other
    own_key: Mapped[bool] = mapped_column(Boolean, default=False)  # the person pasted a CSR
    why: Mapped[str] = mapped_column(String(500), default="")
    csr: Mapped[str] = mapped_column(Sealed("cert_request.csr"))
    status: Mapped[str] = mapped_column(String(10), default="Waiting")
    reason: Mapped[str] = mapped_column(String(500), default="")
    sent: Mapped[dt.datetime] = When()


class Certificate(Base):
    __tablename__ = "certificate"
    id: Mapped[str] = Id()
    request_id: Mapped[str | None] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(253))
    kind: Mapped[str] = mapped_column(String(10))  # CA, Linux, Windows, Other
    is_root: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)  # admins only
    aliases: Mapped[list] = mapped_column(Json, default=list)
    ips: Mapped[list] = mapped_column(Json, default=list)
    pem: Mapped[str] = mapped_column(Sealed("certificate.pem"))
    expires: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    added: Mapped[dt.datetime] = When()


# ---------- network

class Element(Base):
    """One component of the dependency map, such as a switch, a cluster or an application. Subnets are used on components."""
    __tablename__ = "element"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    kind: Mapped[str] = mapped_column(String(40))
    descr: Mapped[str] = mapped_column(String(300), default="")
    env: Mapped[str] = mapped_column(String(40), default="")
    fqdns: Mapped[list] = mapped_column(Json, default=list)
    ips: Mapped[list] = mapped_column(Json, default=list)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False)  # admins only
    everything: Mapped[str] = mapped_column(String(5), default="")  # stop or limit: every other component needs it, such as DNS
    # the component it belongs to, such as a node in its cluster: on the map, the parts of one component fold into one box
    # No foreign key: backups and copies load components in any order. Deleting a component clears it here.
    part: Mapped[str | None] = mapped_column(String(32))
    # what it needs some of, not all: [{"ids": [...], "need": 2, "k": "stop"}], such as a cluster and its CVMs
    groups: Mapped[list] = mapped_column(Json, default=list)
    # its network, such as a node: [{"name": "vs0", "use", "bond", "mode", "stop": true, "nics": [{"nic": "eth0", "sw": switch id, "port": "Ethernet1/1"}]}]
    net: Mapped[list] = mapped_column(Json, default=list)
    # What each of its addresses is for, {"10.0.0.5": "API server VIP"}; address ranges it owns, [{"role", "from", "to"}];
    # networks used inside it that are not in Network, [{"role": "Pod network", "cidr"}]; and how it was made, {"platform", "dist", "cni"}
    roles: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    ranges: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))
    nets: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    access: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))  # ways in: web page, SSH, RDP...
    # 2.3c, the map of the whole company: where it is (a site, a room, a row or a rack: a place id; no foreign key, as for parts),
    # its lowest unit and its height in a rack, and the team that owns it (a team id), for the boxes other teams see locked
    place: Mapped[str] = mapped_column(String(32), default="", server_default="")
    u: Mapped[int | None] = mapped_column(Integer)
    uh: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    team: Mapped[str] = mapped_column(String(32), default="", server_default="")


class Dependency(Base):
    """One component needs another. Without it, it stops, or it works with limits."""
    __tablename__ = "dependency"
    element_id: Mapped[str] = mapped_column(ForeignKey("element.id", ondelete="CASCADE"), primary_key=True)
    needs_id: Mapped[str] = mapped_column(ForeignKey("element.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(5), default="stop")  # stop or limit


class Subnet(Base):
    __tablename__ = "subnet"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(40))
    cidr: Mapped[str] = mapped_column(String(18))
    lo: Mapped[int] = mapped_column(BigInteger)
    hi: Mapped[int] = mapped_column(BigInteger)
    gw: Mapped[str] = mapped_column(String(15), default="")
    vlan: Mapped[str] = mapped_column(String(4), default="")
    who: Mapped[str] = mapped_column(String(5), default="all")  # all, group, user
    cloud: Mapped[str] = mapped_column(String(32), default="", server_default="")  # 2.4c: the cloud account it belongs to (Clouds)
    groups: Mapped[list] = mapped_column(Json, default=list)
    person: Mapped[str] = mapped_column(Name(), default="")
    right: Mapped[str] = mapped_column(String(6), default="take")  # take, manage
    envs: Mapped[list] = mapped_column(Json, default=list)
    els: Mapped[list] = mapped_column(Json, default=list)
    ranges: Mapped[list] = mapped_column(Json, default=list)
    scan: Mapped[dict | None] = mapped_column(Json)  # the last scan: when, by whom, and what answered
    # 2.1: its name on each cluster, as Prism Central gives it: [{"name": "vm-120", "clname": "anna", "cl": component id or ""}]
    aliases: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))
    # 2.2: Ask for a subnet hands out only free subnets, already on the switches (routes/freesubnets.py)
    free: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    free_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # on two sites: {"on": true, "how": "fvn" | "fabric", "sites": [{"region": "Paris · DC1", "cls": [cluster ids]}, {...}]}
    stretch: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    # given through a demand: {"demand", "num", "to", "at", "by"}; empty when not given that way
    given: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    # 2.3c, Disaster recovery: where it recovers when its own range is not on the recovery site, paired once by an admin:
    # {"to": the name of the subnet on the recovery cluster, "test": the name of its test subnet, "by", "at"}
    recovers: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))


class IpAddress(Base):
    """One taken address. The primary key makes it impossible for two people to take the same one."""
    __tablename__ = "ip_address"
    subnet_id: Mapped[str] = mapped_column(ForeignKey("subnet.id", ondelete="CASCADE"), primary_key=True)
    ip: Mapped[str] = mapped_column(String(15), primary_key=True)
    host: Mapped[str] = mapped_column(String(63), default="")
    fqdn: Mapped[str] = mapped_column(String(253), default="")
    fn: Mapped[str] = mapped_column(String(60), default="")
    owner: Mapped[str] = mapped_column(Name())


# ---------- API forms

class ApiModel(Base):
    __tablename__ = "api_model"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(60), unique=True)
    ver: Mapped[int] = mapped_column(Integer, default=1)
    ops: Mapped[list] = mapped_column(Json, default=list)
    titles: Mapped[dict] = mapped_column(Json, default=dict)  # action id: its title, so that lists need not read "ops"


class ApiEnvironment(Base):
    __tablename__ = "api_environment"
    id: Mapped[str] = Id()
    model: Mapped[str] = mapped_column(ForeignKey("api_model.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    url: Mapped[str] = mapped_column(String(300))
    login: Mapped[str] = mapped_column(String(10), default="full")  # full, short, pve
    realm: Mapped[str] = mapped_column(String(60), default="")  # Proxmox realm
    shared: Mapped[bool] = mapped_column(Boolean, default=False)
    owner: Mapped[str] = mapped_column(Name())


class ApiForm(Base):
    __tablename__ = "api_form"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(ForeignKey("api_model.id", ondelete="CASCADE"))
    op: Mapped[str] = mapped_column(String(300))
    shared: Mapped[bool] = mapped_column(Boolean, default=False)
    owner: Mapped[str] = mapped_column(Name())
    fields: Mapped[list] = mapped_column(Json, default=list)


class ApiCall(Base):
    __tablename__ = "api_call"
    id: Mapped[str] = Id()
    at: Mapped[dt.datetime] = When()
    form: Mapped[str] = mapped_column(String(60))
    env: Mapped[str] = mapped_column(String(60))
    by: Mapped[str] = mapped_column(Name())
    account: Mapped[str] = mapped_column(Name())
    status: Mapped[int] = mapped_column(Integer, default=0)
    result: Mapped[str] = mapped_column(Sealed("api_call.result"))
    req: Mapped[str] = mapped_column(Sealed("api_call.req"), default="")
    resp: Mapped[str] = mapped_column(Sealed("api_call.resp"), default="")


# Copied in this order when the content moves to another server, so that links are always satisfied.
CONTENT = [
    Setting, Directory, GroupRight, Person, Audit, Server, Account, AccountPassword, AccountServer, PersonalSecret,
    CertRequest, Certificate, Element, Dependency, Subnet, IpAddress, ApiModel, ApiEnvironment, ApiForm, ApiCall,
]
# Not worth moving: people simply sign in again.
TEMPORARY = [Session, LoginAttempt, SsoState]


# ---------- teams and approvals

class Team(Base):
    """People of one or more directory groups. Being in a team also gives the User right."""
    __tablename__ = "team"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(40), unique=True)
    groups: Mapped[list] = mapped_column(Json, default=list)  # "dir_id|group"


class AccessRequest(Base):
    """Someone asks to see the password of an account that needs approval."""
    __tablename__ = "access_request"
    id: Mapped[str] = Id()
    account_id: Mapped[str] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), index=True)
    who: Mapped[str] = mapped_column(Name())
    why: Mapped[str] = mapped_column(String(200))
    hours: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="wait")  # wait, open, refused, cancelled, ended
    by: Mapped[str] = mapped_column(Name(), default="")
    note: Mapped[str] = mapped_column(String(200), default="")
    how: Mapped[str] = mapped_column(String(80), default="")  # how an access ended
    at: Mapped[dt.datetime] = When()
    until: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    seen: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


# ---------- projects

class Project(Base):
    __tablename__ = "project"
    id: Mapped[str] = Id()
    title: Mapped[str] = mapped_column(String(80))
    why: Mapped[str] = mapped_column(String(300), default="")
    owner_user: Mapped[str] = mapped_column(Name(), default="")
    owner_team: Mapped[str] = mapped_column(String(32), default="")
    admin: Mapped[str] = mapped_column(Name())
    start: Mapped[dt.date] = mapped_column(Date)
    due: Mapped[dt.date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(5), default="todo")  # todo, doing, wait, done
    links: Mapped[list] = mapped_column(Json, default=list)  # "a|account id" or "s|server id"
    past: Mapped[list] = mapped_column(Names(), default=list)  # people who gave it away: they still see it
    objective: Mapped[str] = mapped_column(Text, default="")
    critical: Mapped[bool] = mapped_column(Boolean, default=False)  # marked by a manager
    firm: Mapped[dt.date | None] = mapped_column(Date)  # the due date of a critical project; "due" is then the estimated one
    created: Mapped[dt.datetime] = When()


class ProjectLog(Base):
    __tablename__ = "project_log"
    id: Mapped[str] = Id()
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name())
    text: Mapped[str] = mapped_column(Sealed("project_log.text"))


class ProjectRequest(Base):
    """Someone who is not an admin asks for a project. An admin answers."""
    __tablename__ = "project_request"
    id: Mapped[str] = Id()
    who: Mapped[str] = mapped_column(Name())
    title: Mapped[str] = mapped_column(String(80))
    why: Mapped[str] = mapped_column(String(300))
    start: Mapped[dt.date] = mapped_column(Date)
    due: Mapped[dt.date] = mapped_column(Date)
    links: Mapped[list] = mapped_column(Json, default=list)
    status: Mapped[str] = mapped_column(String(10), default="wait")  # wait, approved, refused, cancelled
    by: Mapped[str] = mapped_column(Name(), default="")
    note: Mapped[str] = mapped_column(String(200), default="")
    project_id: Mapped[str] = mapped_column(String(32), default="")
    objective: Mapped[str] = mapped_column(Text, default="")
    urls: Mapped[str | None] = mapped_column(Sealed("project_request.urls"), default="[]")  # JSON list of {name, url}; empty before 1.0b
    use: Mapped[dict] = mapped_column(Json, default=dict)  # 2.3c: a business use case: who, rto, rpo, envs, needed (Business view)
    at: Mapped[dt.datetime] = When()


class ProjectLink(Base):
    __tablename__ = "project_link"
    id: Mapped[str] = Id()
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Sealed("project_link.name"))
    url: Mapped[str] = mapped_column(Sealed("project_link.url"))
    by: Mapped[str] = mapped_column(Name())
    at: Mapped[dt.datetime] = When()


class ProjectFile(Base):
    """A document or a diagram of a project. Always sent as a download, never shown inside the pages."""
    __tablename__ = "project_file"
    id: Mapped[str] = Id()
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Sealed("project_file.name"))
    size: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    by: Mapped[str] = mapped_column(Name())
    at: Mapped[dt.datetime] = When()


class ProjectRequestFile(Base):
    """A document sent with a request for a project. It becomes a file of the project when an admin agrees."""
    __tablename__ = "project_request_file"
    id: Mapped[str] = Id()
    request_id: Mapped[str] = mapped_column(ForeignKey("project_request.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Sealed("project_request_file.name"))
    size: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)  # encrypted, tied to "request file:<id>"
    at: Mapped[dt.datetime] = When()


class DueRequest(Base):
    """Someone who is not a manager asks to move the due date of a critical project. Another manager answers."""
    __tablename__ = "due_request"
    id: Mapped[str] = Id()
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    who: Mapped[str] = mapped_column(Name())
    old: Mapped[dt.date] = mapped_column(Date)
    new: Mapped[dt.date] = mapped_column(Date)
    why: Mapped[str] = mapped_column(Sealed("due_request.why"))
    status: Mapped[str] = mapped_column(String(10), default="wait")  # wait, approved, refused, cancelled
    by: Mapped[str] = mapped_column(Name(), default="")
    note: Mapped[str] = mapped_column(Sealed("due_request.note"), default="")
    at: Mapped[dt.datetime] = When()


class ProjectNote(Base):
    """2.6k, the journal of a project (Jerem, 22 December 2026, 22:13): what people write themselves. ProjectLog is what IT Factory writes."""
    __tablename__ = "project_note"
    id: Mapped[str] = Id()
    project_id: Mapped[str] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"), index=True)
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name())
    kind: Mapped[str] = mapped_column(String(7), default="done", server_default="done")  # done, ticket, works, problem, plan
    text: Mapped[str] = mapped_column(Sealed("project_note.text"))
    party: Mapped[str] = mapped_column(Sealed("project_note.party"), default="")  # a ticket: with whom
    num: Mapped[str] = mapped_column(String(60), default="", server_default="")  # its number there
    url: Mapped[str] = mapped_column(Sealed("project_note.url"), default="")
    day: Mapped[dt.date | None] = mapped_column(Date)  # planned: for when
    closed: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # a ticket closed, a planned line done
    closed_by: Mapped[str] = mapped_column(Name(), default="", server_default="")


# Teams, approvals and projects, in the copies and backups too.
CONTENT += [AccountPlace, Team, AccessRequest, Project, ProjectLog, ProjectRequest, ProjectLink, ProjectFile, ProjectRequestFile, DueRequest, ProjectNote]


# ---------- phone codes and sign-in numbers

class PersonCode(Base):
    """The phone code (TOTP, RFC 6238) of a person. "next" holds a new one being set up, until its first code is right."""
    __tablename__ = "person_code"
    person: Mapped[str] = mapped_column(Name(), primary_key=True)
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)
    next: Mapped[bytes | None] = mapped_column(LargeBinary)
    on: Mapped[bool] = mapped_column(Boolean, default=False)
    last_step: Mapped[int] = mapped_column(BigInteger, default=0)  # a code works only once
    recovery: Mapped[list] = mapped_column(Json, default=list)  # keyed hashes of the recovery codes not used yet
    changed: Mapped[dt.datetime] = When()


class PendingSignIn(Base):
    """A right password waiting for its phone code: five minutes and five tries at most."""
    __tablename__ = "pending_sign_in"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)  # only a hash of the cookie
    person: Mapped[str] = mapped_column(Name())
    name: Mapped[str] = mapped_column(Sealed("pending_sign_in.name"), default="")
    attempt: Mapped[str] = mapped_column(Name())  # what wrong codes count against, as for wrong passwords
    dir_id: Mapped[str] = mapped_column(String(32))
    groups: Mapped[list] = mapped_column(Json, default=list)
    way: Mapped[str] = mapped_column(String(16))
    secret: Mapped[bytes | None] = mapped_column(LargeBinary)  # set when the phone code is set up during this sign-in
    tries: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[dt.datetime] = When()


class SignInCount(Base):
    """Sign-ins by person, way and result, for Logs and monitoring and Prometheus. Kept when Activity is cleaned."""
    __tablename__ = "sign_in_count"
    person: Mapped[str] = mapped_column(Name(), primary_key=True)
    way: Mapped[str] = mapped_column(String(16), primary_key=True)
    result: Mapped[str] = mapped_column(String(20), primary_key=True)
    n: Mapped[int] = mapped_column(BigInteger, default=0)
    last: Mapped[dt.datetime] = When()
    ip: Mapped[str] = mapped_column(String(64), default="")


CONTENT += [PersonCode, SignInCount]
TEMPORARY += [PendingSignIn]


# ---------- the sign-in page, and VPCs over the physical network

class LookFile(Base):
    """The picture or the logo of the sign-in page. Not secret: everyone sees them before signing in.

    Checked and cleaned of photo details (EXIF, XMP, comments) before it is stored.
    """
    __tablename__ = "look_file"
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)  # pic or logo
    type: Mapped[str] = mapped_column(String(20))  # image/png, image/jpeg or image/webp
    data: Mapped[bytes] = mapped_column(LargeBinary)
    hash: Mapped[str] = mapped_column(String(16))  # part of its address, so browsers keep it until it changes
    name: Mapped[str] = mapped_column(String(200), default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    changed: Mapped[dt.datetime] = When()


class VpcExternal(Base):
    """A network of the underlay that VPCs reach the outside through: behind NAT (floating IPs), or routed with BGP."""
    __tablename__ = "vpc_external"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(63), unique=True)
    cidr: Mapped[str] = mapped_column(String(18))
    vlan: Mapped[str] = mapped_column(String(4), default="")
    nat: Mapped[bool] = mapped_column(Boolean, default=True)
    changed: Mapped[dt.datetime] = When()


class Vpc(Base):
    """A VPC of Nutanix Flow Virtual Networking, or a Tier-1 gateway of VMware NSX.

    Each is an address space of its own, so the same range may be used in two of them. Its subnets, floating IPs and BGP are small lists kept with it.
    """
    __tablename__ = "vpc"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(63), unique=True)
    platform: Mapped[str] = mapped_column(String(8))  # nutanix or nsx
    mode: Mapped[str] = mapped_column(String(5))  # nat or nonat
    # No foreign key, as for components: copies load tables in any order. Deleting an external network in use is refused.
    external: Mapped[str] = mapped_column(String(32), default="")
    tier0: Mapped[str] = mapped_column(String(63), default="")  # NSX only
    subnets: Mapped[list] = mapped_column(Json, default=list)  # [{"name", "cidr", "gw", "stretch"}]
    fips: Mapped[list] = mapped_column(Json, default=list)  # [{"ext", "int", "vm"}]
    bgp: Mapped[dict] = mapped_column(Json, default=dict)  # {"asn", "gws": [{"name", "ip"}], "peers": [{"name", "ip", "asn"}]}
    changed: Mapped[dt.datetime] = When()


class AdDns(Base):
    """2.6k: what the last reading found in the DNS of one Active Directory (addns.py). Read again every night: neither in the backups nor in the moves."""
    __tablename__ = "ad_dns"
    dir_id: Mapped[str] = mapped_column(ForeignKey("directory.id", ondelete="CASCADE"), primary_key=True)
    at: Mapped[dt.datetime] = When()
    doc: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))


class DnsChange(Base):
    """2.6k: one change of the DNS of an Active Directory: its steps, what each record was (for Undo), and what the DNS servers answer since."""
    __tablename__ = "dns_change"
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)  # DNS-0001
    dir_id: Mapped[str] = mapped_column(String(32), index=True)
    kind: Mapped[str] = mapped_column(String(6))  # add, change, remove, undo
    title: Mapped[str] = mapped_column(String(200))
    why: Mapped[str] = mapped_column(Sealed("dns_change.why"), default="")
    by: Mapped[str] = mapped_column(Name())
    at: Mapped[dt.datetime] = When()
    state: Mapped[str] = mapped_column(String(7), default="wait", server_default="wait")  # wait, refused, written, failed, undone
    answered: Mapped[str] = mapped_column(Name(), default="", server_default="")  # the other admin, where an approval is needed
    note: Mapped[str] = mapped_column(String(300), default="", server_default="")  # why it was refused, or why it failed
    body: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # what was asked
    doc: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # steps, nodes (before and after), net, ask


CONTENT += [DnsChange]


class DevopsTool(Base):
    """2.6j, Applications, DevOps tools (Jerem, 22 December 2026, 18:38): one tool of a team. IT Factory asks it, and never changes it."""
    __tablename__ = "devops_tool"
    id: Mapped[str] = Id()
    key: Mapped[str] = mapped_column(String(20), default="", server_default="")  # devops.TOOLS
    name: Mapped[str] = mapped_column(String(80), default="", server_default="")
    url: Mapped[str] = mapped_column(String(300), default="", server_default="")
    about: Mapped[str] = mapped_column(String(300), default="", server_default="")
    el: Mapped[str] = mapped_column(String(32), default="", server_default="")  # its component, if it has one
    reader: Mapped[str] = mapped_column(String(32), default="", server_default="")  # the vault account it is read with
    env: Mapped[str] = mapped_column(String(40), default="", server_default="")  # the environment of that account's password
    acc: Mapped[str] = mapped_column(String(32), default="", server_default="")  # the vault account people open it with
    sso: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))  # it opens by itself, with the sign-in people have
    on: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))  # read by itself, every few minutes
    groups: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))  # the AD groups that see it; "*": everyone with the menu
    read: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # what the last reading found
    at: Mapped[dt.datetime] = When()  # when it was read
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")


class AppIcon(Base):
    """2.6j: the icon of a tool, a database or a product, chosen by an admin, made small by the browser and cleaned here. Not secret."""
    __tablename__ = "app_icon"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)  # awx, postgresql…, or tool-<id> for one tool
    data: Mapped[bytes] = mapped_column(LargeBinary)  # PNG
    hash: Mapped[str] = mapped_column(String(16), default="", server_default="")  # part of its address: browsers keep it until it changes
    name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    changed: Mapped[dt.datetime] = When()


CONTENT += [LookFile, VpcExternal, Vpc]


# ---------- licences, seen by admins only

class LicenceProduct(Base):
    """What a licence is for, and what it attaches to.

    Every server of a category (Windows editions), a vCenter, clusters of a vCenter (ESXi), a Prism Central (Nutanix licence file),
    components of a type, or nothing.
    """
    __tablename__ = "licence_product"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    vendor: Mapped[str] = mapped_column(String(60), default="")
    rule: Mapped[str] = mapped_column(String(4))  # cat, vc, vcc, pc, type or none
    cat: Mapped[str] = mapped_column(String(80), default="")  # rule cat: the category of servers
    type: Mapped[str] = mapped_column(String(80), default="")  # rule type: the component type
    keep: Mapped[str] = mapped_column(String(6), default="serial")  # serial, file or both
    unit: Mapped[str] = mapped_column(String(30), default="")  # what the quantity counts: servers, CPU cores...
    changed: Mapped[dt.datetime] = When()


class Licence(Base):
    """One licence: its serial number and its file are encrypted, and so are the renewal contact and the note.

    Only the last 5 characters of the serial stay readable, to tell licences apart in the list.
    """
    __tablename__ = "licence"
    id: Mapped[str] = Id()
    # No foreign keys, as for VPCs: deleting a product that has licences is refused.
    product: Mapped[str] = mapped_column(String(32), index=True)
    serial: Mapped[str] = mapped_column(Sealed("licence.serial"), default="")
    tail: Mapped[str] = mapped_column(String(5), default="")
    file_name: Mapped[str] = mapped_column(Sealed("licence.file_name"), default="")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    file_data: Mapped[bytes | None] = mapped_column(LargeBinary)  # encrypted, tied to "licence file:<id>"
    qty: Mapped[str] = mapped_column(String(7), default="")
    end: Mapped[dt.date | None] = mapped_column(Date)  # none: it never ends
    vc: Mapped[str] = mapped_column(String(48), default="")  # a vCenter: a component, or ip:<address> taken from a VMware cluster
    pc: Mapped[str] = mapped_column(String(32), default="")  # a Prism Central
    comps: Mapped[list] = mapped_column(Json, default=list)  # the clusters of the vCenter, or the components of the type
    contact: Mapped[str] = mapped_column(Sealed("licence.contact"), default="{}")  # {"name", "company", "email", "phone"}
    note: Mapped[str] = mapped_column(Sealed("licence.note"), default="")
    by: Mapped[str] = mapped_column(Name())
    changed: Mapped[dt.datetime] = When()


CONTENT += [LicenceProduct, Licence]


class Booking(Base):
    """One booking of one or two AHV clusters, for some days (1.5).

    The justification, the network details, the reason of a refusal, the history and the names of the people are encrypted; the dates, the clusters and the status are not, to find conflicts.
    """
    __tablename__ = "booking"
    id: Mapped[str] = Id()
    who: Mapped[str] = mapped_column(Name(), index=True)  # the person who asked
    who_name: Mapped[str] = mapped_column(Sealed("booking.who_name"), default="")
    clusters: Mapped[list] = mapped_column(Json, default=list)  # one or two component ids, AHV clusters; no foreign keys, as for licences
    start: Mapped[dt.date] = mapped_column(Date, index=True)
    end: Mapped[dt.date] = mapped_column(Date, index=True)  # the last day, included
    what: Mapped[str] = mapped_column(String(40), default="")  # one of the deployment choices of the setting "booking"
    size: Mapped[str] = mapped_column(String(5), default="whole")  # whole or part
    cpu: Mapped[str] = mapped_column(String(4), default="")
    mem: Mapped[str] = mapped_column(String(5), default="")  # GB
    disk: Mapped[str] = mapped_column(String(5), default="")  # TB
    net: Mapped[str] = mapped_column(String(4), default="vlan")  # vlan, vpc or none
    net_text: Mapped[str] = mapped_column(Sealed("booking.net_text"), default="")
    rep: Mapped[bool] = mapped_column(Boolean, default=False)  # replication between the two clusters
    after: Mapped[str] = mapped_column(String(5), default="clean")  # clean or keep
    why: Mapped[str] = mapped_column(Sealed("booking.why"), default="")
    st: Mapped[str] = mapped_column(String(9), default="booked", index=True)  # booked, wait, refused, cancelled
    by: Mapped[str] = mapped_column(Name(), default="")  # the admin who answered
    reason: Mapped[str] = mapped_column(Sealed("booking.reason"), default="")
    log: Mapped[str] = mapped_column(Sealed("booking.log"), default="[]")  # [[ISO time, what happened], ...]
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()
    # 2.2, a cluster to deploy (clusters holds one ClusterDef id): its runs and what they made, as JSON, encrypted; no password.
    # {"runs": [{"what": "deploy" | "reimage" | "destroy" | "keep", "state": "running" | "ok" | "failed", "steps": [...], ...}],
    #  "cluster": component id, "acc": vault account id, "secret": personal secret id, "fc": imaged cluster uuid, "pins": {...}, "ended": how}
    dep: Mapped[str | None] = mapped_column(Sealed("booking.dep"))


class ClusterDef(Base):
    """2.2: a cluster that can be booked, then deployed by an admin (Administration, Cluster deployment).

    Its nodes (one block, positions A to D) and its addresses, held in Network under the names of its parts while it is
    not deployed, so that nobody takes them. Passwords are vault accounts: only their ids are here.
    """
    __tablename__ = "cluster_def"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(40), unique=True)  # the cluster's name, and of its parts: <name>-1, <name>-1-cvm
    where: Mapped[str] = mapped_column(String(80), default="")  # the site, such as Paris · DC1
    model: Mapped[str] = mapped_column(String(40), default="")
    n: Mapped[int] = mapped_column(Integer, default=3)  # nodes
    rf: Mapped[int] = mapped_column(Integer, default=2)
    aos: Mapped[str] = mapped_column(String(30), default="")  # versions, as shown
    ahv: Mapped[str] = mapped_column(String(30), default="")
    aos_file: Mapped[str] = mapped_column(String(200), default="")  # the AOS package and the AHV ISO, as named on the image server
    ahv_file: Mapped[str] = mapped_column(String(200), default="")
    meth: Mapped[str] = mapped_column(String(3), default="fnd")  # fnd (Foundation VM), fc (Foundation Central API), ztf
    serial: Mapped[str] = mapped_column(String(40), default="")  # the block serial
    subnet_id: Mapped[str] = mapped_column(String(32), default="")  # the subnet of the hosts, CVMs, VIP and DSIP; no foreign key, as for components
    host0: Mapped[str] = mapped_column(String(15), default="")  # first address of each kind; the next nodes take the next ones
    cvm0: Mapped[str] = mapped_column(String(15), default="")
    ipmi0: Mapped[str] = mapped_column(String(15), default="")
    vip: Mapped[str] = mapped_column(String(15), default="")
    dsip: Mapped[str] = mapped_column(String(15), default="")
    ipmi_user: Mapped[str] = mapped_column(String(32), default="ADMIN")
    ipmi_mode: Mapped[str] = mapped_column(String(4), default="same")  # same (one vault account) or node (one per node)
    ipmi_acc: Mapped[str] = mapped_column(String(32), default="")
    ipmi_per: Mapped[list] = mapped_column(Json, default=list)  # vault account ids, one per node
    ipmi_rotate: Mapped[bool] = mapped_column(Boolean, default=False)  # a new IPMI password on each node after deployment
    adm: Mapped[str] = mapped_column(String(3), default="gen")  # gen: a new admin password at each deployment; acc: always adm_acc
    adm_acc: Mapped[str] = mapped_column(String(32), default="")
    pc: Mapped[str] = mapped_column(String(32), default="")  # the Prism Central it is registered to, with ZTF
    dns: Mapped[list] = mapped_column(Json, default=list)
    ntp: Mapped[list] = mapped_column(Json, default=list)
    domain: Mapped[str] = mapped_column(String(200), default="")
    kept: Mapped[bool] = mapped_column(Boolean, default=False)  # kept as a cluster of the lab at the end of a booking: offered no more
    pins: Mapped[dict] = mapped_column(Json, default=dict)  # certificates of the BMCs as first seen: {"10.0.0.61": "sha256 hex"}
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


CONTENT += [ClusterDef, Booking]


# ---------- IT demands

class DemandForm(Base):
    """A form that admins design and publish in IT demands, like a custom form of Aria Automation.

    The columns hold the draft. `live` is the copy that people fill, made when an admin publishes, so a draft
    can change without changing what people see. The choices people typed in a list ("offers") are encrypted,
    as they come from answers.
    """
    __tablename__ = "demand_form"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    cat: Mapped[str] = mapped_column(String(40), default="")  # the category it is shown under in IT demands
    descr: Mapped[str] = mapped_column(String(300), default="")
    icon: Mapped[str] = mapped_column(String(12), default="other")
    fields: Mapped[list] = mapped_column(Json, default=list)  # the fields, in order; see routes/demands.py
    who: Mapped[dict] = mapped_column(Json, default=dict)  # who can ask: {"mode": "all" | "teams" | "admins", "teams": [team ids]}
    approve: Mapped[bool] = mapped_column(Boolean, default=True)  # a manager, not the person who asked, approves first
    team: Mapped[str] = mapped_column(String(32), default="")  # the team that answers; empty: the admins
    time: Mapped[str] = mapped_column(String(40), default="")  # expected time, as text: "2 working days"
    live: Mapped[dict | None] = mapped_column(Json)  # the published copy; None until the first publish
    on: Mapped[bool] = mapped_column(Boolean, default=False)  # published and shown in IT demands
    offers: Mapped[str] = mapped_column(Sealed("demand_form.offers"), default="[]")  # [{"id", "f", "v", "num"}]: new choices to keep or not
    auto: Mapped[dict] = mapped_column(Json, default=dict)  # automation (1.9b): {"on", "when", "done", "steps"}; see automation.py. No secret: accounts by id
    by: Mapped[str] = mapped_column(Name(), default="")
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


class Demand(Base):
    """One IT demand: the answers to a published form, then the manager's approval and the team's work.

    The answers, the names, the reason and the messages are encrypted. The status, the team and the dates are not,
    so the lists can be filtered.
    """
    __tablename__ = "demand"
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)  # shown as DEM-0012
    form_id: Mapped[str] = mapped_column(String(32), default="", index=True)  # no foreign key: a demand outlives its form
    form_name: Mapped[str] = mapped_column(String(80), default="")
    icon: Mapped[str] = mapped_column(String(12), default="other")
    who: Mapped[str] = mapped_column(Name(), index=True)
    who_name: Mapped[str] = mapped_column(Sealed("demand.who_name"), default="")
    answers: Mapped[str] = mapped_column(Sealed("demand.answers"), default="[]")  # [{"f", "label", "kind", "show", "v"}]
    needed: Mapped[dt.date | None] = mapped_column(Date)
    project: Mapped[str] = mapped_column(String(32), default="")
    approve: Mapped[bool] = mapped_column(Boolean, default=True)
    team: Mapped[str] = mapped_column(String(32), default="", index=True)
    tname: Mapped[str] = mapped_column(String(40), default="")  # the team's name when it was sent
    st: Mapped[str] = mapped_column(String(9), default="wait", index=True)  # wait, todo, doing, done, refused, cancelled
    mgr: Mapped[str] = mapped_column(Name(), default="")  # the manager who answered
    taker: Mapped[str] = mapped_column(Name(), default="")  # the team member who took it
    reason: Mapped[str] = mapped_column(Sealed("demand.reason"), default="")  # why it was refused, or the note when done
    log: Mapped[str] = mapped_column(Sealed("demand.log"), default="[]")  # [[ISO time, name, text, "msg" | "event"]]
    auto: Mapped[dict] = mapped_column(Json, default=dict)  # the automation of the form when it was sent, with its fields: what the manager approves
    runs: Mapped[str | None] = mapped_column(Sealed("demand.runs"))  # [{"state", "at", "by", "steps": [{"name", "req", "status", "ok", "result", "answer", "kept"}]}]
    # 2.2, Ask for a subnet: {"env", "st", "sites": [{"region", "cls"}], "n", "ip", "given"}; no text people wrote (that stays in answers)
    ask: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))
    handout: Mapped[str | None] = mapped_column(Sealed("demand.handout"))  # 2.2: a reset password shown once to the person who asked; gone after 24 hours
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


CONTENT += [DemandForm, Demand]


class AppToken(Base):
    """2.2: a token an application uses to read the current password of some vault accounts (rotation in AD).

    Only a keyed hash of the token is kept. It opens the accounts listed, from the addresses listed, until its end date.
    """
    __tablename__ = "app_token"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(60), unique=True)
    hash: Mapped[str] = mapped_column(String(64), unique=True)
    accounts: Mapped[list] = mapped_column(Json, default=list)  # vault account ids
    cidrs: Mapped[list] = mapped_column(Json, default=list)  # addresses or ranges it may read from
    ends: Mapped[dt.date | None] = mapped_column(Date)
    last: Mapped[dict] = mapped_column(Json, default=dict)  # {"at", "ip", "acc"}: the last read
    by: Mapped[str] = mapped_column(Name(), default="")
    at: Mapped[dt.datetime] = When()


CONTENT += [AppToken]


class _FlowTotal:
    """2.2: hits of Flow Network Security, added up. Only the receiver it-factory-flows writes them (itfactory/flows.py).

    They are neither in CONTENT nor in TEMPORARY: not backed up, not moved, not wiped. The next hit logs count again.
    """
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), primary_key=True)  # the start of the hour or of the day
    src: Mapped[str] = mapped_column(String(45), primary_key=True)
    dst: Mapped[str] = mapped_column(String(45), primary_key=True)
    port: Mapped[int] = mapped_column(Integer, primary_key=True)
    proto: Mapped[str] = mapped_column(String(8), primary_key=True)
    action: Mapped[str] = mapped_column(String(16), primary_key=True)
    policy: Mapped[str] = mapped_column(String(128), primary_key=True)
    n: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))


class FlowHour(_FlowTotal, Base):
    """By hour: the detail of each VM, kept 14 days by default."""
    __tablename__ = "flow_hour"
    __table_args__ = (Index("flow_hour_src", "src", "at"), Index("flow_hour_dst", "dst", "at"))


class FlowDay(_FlowTotal, Base):
    """By day, kept 90 days by default."""
    __tablename__ = "flow_day"
    __table_args__ = (Index("flow_day_src", "src", "at"), Index("flow_day_dst", "dst", "at"))


class Task(Base):
    """2.3: a long job (a scan, a Prism reading, an automation run, a deployment...), kept in the database.

    The server that runs it writes "beat" at least every half minute: a lease. A row still running whose beat is older
    than three minutes belongs to a server that stopped; another server marks it lost and repairs or takes over the job
    (itfactory/tasks.py). The pages draw the progress bars and the Running tasks panel from these rows.
    No secret is ever written here: titles and details are names, counts and words.
    """
    __tablename__ = "task"
    __table_args__ = (Index("task_state_beat", "state", "beat"), Index("task_kind_ref", "kind", "ref"))
    id: Mapped[str] = Id()
    kind: Mapped[str] = mapped_column(String(20))
    ref: Mapped[str] = mapped_column(String(64), default="")  # the subnet, demand, booking, component... it works on
    title: Mapped[str] = mapped_column(String(200), default="")
    server: Mapped[str] = mapped_column(String(80), default="")  # the copy of IT Factory that runs it
    state: Mapped[str] = mapped_column(String(10), default="running")  # queued, running, done, failed, stopped, lost
    step: Mapped[int] = mapped_column(Integer, default=0)
    steps: Mapped[int] = mapped_column(Integer, default=0)
    step_name: Mapped[str] = mapped_column(String(200), default="")
    done: Mapped[int] = mapped_column(BigInteger, default=0)  # 2.7b: the bytes of a DVD do not fit in an Integer
    total: Mapped[int] = mapped_column(BigInteger, default=0)
    by: Mapped[str] = mapped_column(Name(), default="")
    by_name: Mapped[str] = mapped_column(Sealed("task.by_name"), default="")
    see: Mapped[str] = mapped_column(String(10), default="admin")  # admin: admins and who started it; maint: maintenance admins
    args: Mapped[dict] = mapped_column(Json, default=dict)  # what another server needs to take it over; never a secret
    stop: Mapped[bool] = mapped_column(Boolean, default=False)  # Stop after this step
    detail: Mapped[str] = mapped_column(String(600), default="")
    started: Mapped[dt.datetime] = When()
    beat: Mapped[dt.datetime] = When()
    ended: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


TEMPORARY += [Task]


class RelayFile(Base):
    """2.3: an update file waiting for the server it is addressed to (itfactory/relay.py); deleted once taken."""
    __tablename__ = "relay_file"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # the job, as the task
    data: Mapped[bytes] = mapped_column(LargeBinary)
    at: Mapped[dt.datetime] = When()


TEMPORARY += [RelayFile]


class LocalAccount(Base):
    """2.3: a named local account (jeremie@local): a maintenance admin who signs in without the directory, with a phone code.

    For when Active Directory is down, like the emergency account, but with a name and a phone code. The password is a
    hash (argon2); the code is the person_code of name@local.
    """
    __tablename__ = "local_account"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)  # the part before @local
    hash: Mapped[str] = mapped_column(String(200))
    on: Mapped[bool] = mapped_column(Boolean, default=True)
    by: Mapped[str] = mapped_column(Name(), default="")
    at: Mapped[dt.datetime] = When()


CONTENT += [LocalAccount]


# ---------- 2.3c: the map of the whole company

class Place(Base):
    """A region, a site, a room, a row or a rack, typed by admins (Administration, Places and links) or imported from a CSV file.

    A region holds sites; a site holds rooms, rows and racks; a room holds rows and racks; a row holds racks. No foreign key on
    the parent, as for components: copies load rows in any order, and the page checks the tree before saving it.
    """
    __tablename__ = "place"
    __table_args__ = (Index("place_parent", "parent"),)
    id: Mapped[str] = Id()
    kind: Mapped[str] = mapped_column(String(8))  # region, site, room, row, rack
    name: Mapped[str] = mapped_column(String(80))
    parent: Mapped[str] = mapped_column(String(32), default="")
    # region: {"countries": [...], "owners": "the business people"}; site: {"type": "dc" | "cloud" | "edge" | "office", "city", "metro", "provider"};
    # rack: {"u": 42}
    meta: Mapped[dict] = mapped_column(Json, default=dict)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class PlaceLink(Base):
    """A line between two regions or two sites: dedicated line, internet VPN, satellite, MPLS, SD-WAN or fiber.

    Two lines with the same pair key back each other up: the map draws them as a redundant pair, and a single path in amber.
    """
    __tablename__ = "place_link"
    id: Mapped[str] = Id()
    a: Mapped[str] = mapped_column(String(32))
    b: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(10), default="dedicated")
    provider: Mapped[str] = mapped_column(String(80), default="")
    bw: Mapped[int] = mapped_column(Integer, default=0)  # Mbit/s
    lat: Mapped[float | None] = mapped_column(Float)  # milliseconds
    use: Mapped[int | None] = mapped_column(Integer)  # % used, as typed
    pair: Mapped[str] = mapped_column(String(40), default="")
    a_dev: Mapped[str] = mapped_column(String(32), default="")  # the devices at each end: component ids, or empty
    b_dev: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(String(200), default="")


CONTENT += [Place, PlaceLink]


class DrRequest(Base):
    """2.3c: a request about a recovery plan: a new plan, VMs added to a plan, or a VM taken out of one by its owner.

    A new plan and VMs added have a business justification (Jerem, 16 December 13:42). What a user asks for waits for an admin; what
    an admin asks for is written at once, unless another admin approves in the environment of its VMs: the option of IT operations
    (2.5c, 18 December 16:28; until 2.5a it always waited). IT Factory then checks and writes in Prism Central (a task). A VM taken
    out by its owner needs no approval (13:44), only a reason. The justification, the reason and the names are encrypted.
    """
    __tablename__ = "dr_request"
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)  # shown as DR-0012
    kind: Mapped[str] = mapped_column(String(4))  # new, add, out
    who: Mapped[str] = mapped_column(Name(), index=True)
    who_name: Mapped[str] = mapped_column(Sealed("dr_request.who_name"), default="")
    plan: Mapped[str] = mapped_column(String(80))  # the name of the recovery plan
    plan_id: Mapped[str] = mapped_column(String(64), default="")  # its uuid in Prism Central, once it exists
    pc: Mapped[str] = mapped_column(String(32))  # the Prism Central where the VMs run (a component id)
    to_pc: Mapped[str] = mapped_column(String(32), default="")  # the Prism Central where they start after a disaster
    to_cls: Mapped[list] = mapped_column(Json, default=list)  # the recovery clusters (component ids)
    cat: Mapped[dict] = mapped_column(Json, default=dict)  # {"key", "value", "new": the value does not exist yet}
    vms: Mapped[list] = mapped_column(Json, default=list)  # [{"cl", "id", "n", "tier"}]
    order: Mapped[str] = mapped_column(String(5), default="tier")  # tier (AppTier gives the start order) or all
    tests: Mapped[bool] = mapped_column(Boolean, default=True)  # test subnets too
    policy: Mapped[str] = mapped_column(String(80), default="")  # the protection policy the category is added to, or empty
    why: Mapped[str] = mapped_column(Sealed("dr_request.why"), default="")
    st: Mapped[str] = mapped_column(String(9), default="wait", index=True)  # wait, writing, written, failed, refused, cancelled
    by: Mapped[str] = mapped_column(Name(), default="")  # the admin who answered
    reason: Mapped[str] = mapped_column(Sealed("dr_request.reason"), default="")
    steps: Mapped[list] = mapped_column(Json, default=list)  # [{"what", "detail", "state", "note"}]: what IT Factory writes, and how it went
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


CONTENT += [DrRequest]


# ---------- 2.5a: IT operations, what IT Factory changes in Prism Central

class PrismChange(Base):
    """2.5a: one change of Prism Central, shown as CHG-0041 (Jerem, 17 December 20:50 to 18 December 10:43).

    Its steps are what was shown before the last button, and they are written in order: each has its state, its time and what Prism
    Central answered. A step with "gate" waits for another admin where the environment needs it; one approval covers every such step.
    "undo" keeps the old names for 30 days, "kept" the settings of what was deleted, to create it again. Why, the reason of a refusal
    and the names of people are encrypted.
    """
    __tablename__ = "prism_change"
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # names, ctrmove, subnet, container, policy, protect, enforce, monitor, out, delete, create, setting
    title: Mapped[str] = mapped_column(String(300))
    place: Mapped[str] = mapped_column(String(300), default="")  # where, in words: anna, vortirgen
    envs: Mapped[list] = mapped_column(Json, default=list)  # the environments it touches
    who: Mapped[str] = mapped_column(Name(), index=True)
    who_name: Mapped[str] = mapped_column(Sealed("prism_change.who_name"), default="")
    why: Mapped[str] = mapped_column(Sealed("prism_change.why"), default="")
    st: Mapped[str] = mapped_column(String(9), default="wait", index=True)  # wait, running, done, stopped, refused, cancelled
    gate: Mapped[bool] = mapped_column(Boolean, default=False)  # another admin must approve at least one step
    by: Mapped[str] = mapped_column(Name(), default="")  # the admin who answered
    by_name: Mapped[str] = mapped_column(Sealed("prism_change.by_name"), default="")
    by_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Sealed("prism_change.reason"), default="")  # why it was refused
    steps: Mapped[list] = mapped_column(Json, default=list)
    info: Mapped[dict] = mapped_column(Json, default=dict)  # what the page shows beside the steps: facts, what is lost, what is kept
    undo: Mapped[dict] = mapped_column(Json, default=dict)
    kept: Mapped[list] = mapped_column(Json, default=list)
    pcs: Mapped[list] = mapped_column(Json, default=list)  # the Prism Centrals it writes in (component ids), read again at its end
    demand: Mapped[str] = mapped_column(String(32), default="")  # the IT demand it answers
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


CONTENT += [PrismChange]


# ---------- 2.4a: Security, the protections read from each source

class SecSource(Base):
    """Where Security reads (Jerem, 17 December 14:06): a Prism Central for Nutanix Flow in 2.4a; Kubernetes clusters in 2.4c.

    One row a source; its policies, rules, groups, members and workloads are replaced at each reading that brings them, and what
    changed goes to sec_change. No foreign keys, as for parts: copies load rows in any order.
    """
    __tablename__ = "sec_source"
    __table_args__ = (Index("sec_source_ref", "kind", "ref"),)
    id: Mapped[str] = Id()
    kind: Mapped[str] = mapped_column(String(12))  # flow
    ref: Mapped[str] = mapped_column(String(32), default="")  # the component read: the Prism Central
    name: Mapped[str] = mapped_column(String(80))
    at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # the last reading that brought its rules
    took: Mapped[float | None] = mapped_column(Float)  # seconds the whole reading took
    calls: Mapped[int | None] = mapped_column(Integer)  # calls the whole reading made
    found: Mapped[dict] = mapped_column(Json, default=dict)  # {"policies", "rules", "agroups", "sgroups", "workloads"}
    meta: Mapped[dict] = mapped_column(Json, default=dict)


class SecPolicy(Base):
    """A security policy of a source, such as a Flow application policy: what it secures and how it is set."""
    __tablename__ = "sec_policy"
    __table_args__ = (Index("sec_policy_source", "source"),)
    id: Mapped[str] = Id()
    source: Mapped[str] = mapped_column(String(32))
    ext: Mapped[str] = mapped_column(String(64), default="")  # its own id in the source
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(12))  # application, isolation, quarantine
    mode: Mapped[str] = mapped_column(String(10))  # enforced, monitor, saved
    secures: Mapped[list] = mapped_column(Json, default=list)  # the groups it secures, by name: ["AppType: Shop"]
    meta: Mapped[dict] = mapped_column(Json, default=dict)  # {"hits": hit logs on}
    first: Mapped[dt.datetime] = When()  # first seen
    since: Mapped[dt.datetime] = When()  # since when it is in this mode
    changed: Mapped[dt.datetime] = When()  # the last change seen


class SecRule(Base):
    """One rule of a policy. Each end is a list of {"k": "cat" | "net" | "addr" | "any", "v": its name}; ports as "TCP 443", or "any"."""
    __tablename__ = "sec_rule"
    __table_args__ = (Index("sec_rule_policy", "policy"), Index("sec_rule_source", "source"))
    id: Mapped[str] = Id()
    policy: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(32))
    n: Mapped[int] = mapped_column(Integer, default=0)  # its place in the policy
    dir: Mapped[str] = mapped_column(String(10))  # in, out, within, isolation
    tier: Mapped[list] = mapped_column(Json, default=list)  # the part of what the policy secures it applies to, such as ["AppTier: Web"]; empty: all of it
    src: Mapped[list] = mapped_column(Json, default=list)
    dst: Mapped[list] = mapped_column(Json, default=list)
    ports: Mapped[list] = mapped_column(Json, default=list)
    action: Mapped[str] = mapped_column(String(6), default="allow")  # allow, deny
    meta: Mapped[dict] = mapped_column(Json, default=dict)  # {"svc": the service groups it names}


class SecGroup(Base):
    """What a rule points at: a category (its VMs are its members), an address group or a service group."""
    __tablename__ = "sec_group"
    __table_args__ = (Index("sec_group_source", "source"),)
    id: Mapped[str] = Id()
    source: Mapped[str] = mapped_column(String(32))
    ext: Mapped[str] = mapped_column(String(64), default="")
    kind: Mapped[str] = mapped_column(String(10))  # category, address, service
    name: Mapped[str] = mapped_column(String(160))
    items: Mapped[list] = mapped_column(Json, default=list)  # address: ["10.68.0.0/16", "10.0.0.1-10.0.0.9"]; service: ["TCP 443"]


class SecMember(Base):
    """A workload in a category group: which VMs a rule on "AppType: Shop" reaches."""
    __tablename__ = "sec_member"
    grp: Mapped[str] = mapped_column(String(32), primary_key=True)
    wl: Mapped[str] = mapped_column(String(32), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)


class SecWorkload(Base):
    """A VM a source protects, with its addresses and its categories, as the source read them."""
    __tablename__ = "sec_workload"
    __table_args__ = (Index("sec_workload_source", "source"),)
    id: Mapped[str] = Id()
    source: Mapped[str] = mapped_column(String(32))
    ext: Mapped[str] = mapped_column(String(64), default="")  # the VM's uuid
    kind: Mapped[str] = mapped_column(String(10), default="vm")
    name: Mapped[str] = mapped_column(String(120))
    addrs: Mapped[list] = mapped_column(Json, default=list)
    labels: Mapped[list] = mapped_column(Json, default=list)  # its categories: ["AppType: Shop", "AppTier: Web"]
    cluster: Mapped[str] = mapped_column(String(32), default="")  # the cluster component it runs on, when IT Factory has it


class SecChange(Base):
    """What a reading found added, removed or changed. Also in Activity: Security rules changed."""
    __tablename__ = "sec_change"
    __table_args__ = (Index("sec_change_at", "at"),)
    id: Mapped[str] = Id()
    source: Mapped[str] = mapped_column(String(32))
    at: Mapped[dt.datetime] = When()
    policy: Mapped[str] = mapped_column(String(120), default="")
    what: Mapped[str] = mapped_column(Sealed("sec_change.what"), default="")
    level: Mapped[str] = mapped_column(String(5), default="info")  # info, warn (open to any address, a policy back to Monitor), bad (any address to an admin port)


CONTENT += [SecSource, SecPolicy, SecRule, SecGroup, SecMember, SecWorkload, SecChange]


class ReadonlyServer(Base):
    """2.4b: a read-only server (Deployment and recovery, Add a read-only server). Its asks are signed with its identity key."""
    __tablename__ = "readonly_server"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(32), unique=True)
    address: Mapped[str] = mapped_column(String(45))
    idpub: Mapped[str] = mapped_column(String(64), default="", server_default="")  # base64 of its Ed25519 public key
    slot: Mapped[str] = mapped_column(String(63), default="", server_default="")
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # {"status": what it last said, "alarm": the last alarm said}


class ReadonlyAsk(Base):
    """2.4b: a locked read-only server asks for its keys; the answer is both keys sealed to its one-time pair."""
    __tablename__ = "readonly_ask"
    __table_args__ = (Index("readonly_ask_server", "server", "at"),)
    id: Mapped[str] = Id()
    server: Mapped[str] = mapped_column(String(32))
    at: Mapped[dt.datetime] = When()
    pub: Mapped[dict] = mapped_column(Json)  # {"x", "k", "fp"}
    fp: Mapped[str] = mapped_column(String(48))
    state: Mapped[str] = mapped_column(String(10), default="wait", server_default="wait")  # wait, sent, refused, used, old
    answer: Mapped[dict | None] = mapped_column(Json)
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    done: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class CloudAccount(Base):
    """2.4c: a cloud account, the company's (Administration, Clouds) or a person's own (My clouds). Typed and kept: no cloud API in 2.4c."""
    __tablename__ = "cloud_account"
    __table_args__ = (Index("cloud_account_owner", "owner"),)
    id: Mapped[str] = Id()
    provider: Mapped[str] = mapped_column(String(30))  # aws, azure, gcp, ovh, scaleway, nc2, or one an admin added
    name: Mapped[str] = mapped_column(String(80))
    ids: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # {"account", "tenant", "subscription", "project"}
    regions: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))
    envs: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))
    owner: Mapped[str] = mapped_column(Name(), default="", server_default="")  # "": the company; else the person whose own it is
    team: Mapped[str] = mapped_column(String(32), default="", server_default="")  # the team that owns it (company), or it is shared with (personal)
    seen: Mapped[str] = mapped_column(String(10), default="all", server_default="all")  # all, team, admins (company); me, team (personal)
    console: Mapped[str] = mapped_column(String(300), default="", server_default="")
    vault: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))  # vault account ids (company)
    secrets: Mapped[list] = mapped_column(Json, default=list, server_default=text("'[]'::jsonb"))  # personal secret ids (personal)
    place: Mapped[str] = mapped_column(String(32), default="", server_default="")  # the region of the map it sits in
    purpose: Mapped[str] = mapped_column(String(200), default="", server_default="")
    state: Mapped[str] = mapped_column(String(10), default="company", server_default="company")  # company, personal, asked
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    changed: Mapped[dt.datetime] = When()
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))


CONTENT += [CloudAccount, ReadonlyServer]  # 2.4c; ReadonlyServer (2.4b) moves with the content too
TEMPORARY += [ReadonlyAsk]  # 2.4b: an ask lives a few minutes



class CleanupAsk(Base):
    """2.5g, Clean up by owner (Jerem, 19 December 10:04 and 10:36): one question to one owner, a person or a team, about what nothing uses.

    items: [{"key": "what|pc|id", "what", "pc", "id", "name", "on", "why", "answer": "" | "go" | "keep", "note", "by", "at"}].
    An answer never deletes: an admin deletes after, in Clean up. Kept means not asked again for 90 days.
    """
    __tablename__ = "cleanup_ask"
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)
    owner: Mapped[str] = mapped_column(String(80), index=True)  # p:<person> or t:<team>
    owner_name: Mapped[str] = mapped_column(Sealed("cleanup_ask.owner_name"), default="")
    items: Mapped[list] = mapped_column(Json, default=list)
    who: Mapped[str] = mapped_column(Name(), index=True)  # the admin who asked
    who_name: Mapped[str] = mapped_column(Sealed("cleanup_ask.who_name"), default="")
    st: Mapped[str] = mapped_column(String(6), default="open", index=True)  # open, closed
    due: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    reminded: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    at: Mapped[dt.datetime] = When()
    changed: Mapped[dt.datetime] = When()


CONTENT += [CleanupAsk]


class LibraryFile(Base):
    """2.6g, the Software library (Jerem, 22 December 2026, 09:12): one file. Its bytes are in the folder of the library, under its id."""
    __tablename__ = "library_file"
    __table_args__ = (Index("library_file_product", "product", "state"),)
    id: Mapped[str] = Id()
    product: Mapped[str] = mapped_column(String(40), default="", server_default="")
    version: Mapped[str] = mapped_column(String(60), default="", server_default="")
    kind: Mapped[str] = mapped_column(String(30), default="", server_default="")
    platform: Mapped[str] = mapped_column(String(40), default="", server_default="")
    name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    size: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    sha: Mapped[str] = mapped_column(String(64), default="", server_default="")  # while it comes in: what it must be; once kept: what it is
    state: Mapped[str] = mapped_column(String(10), default="part", server_default="part")  # part, checking, kept, retired
    server: Mapped[str] = mapped_column(String(80), default="", server_default="")  # the server whose disk holds it
    way: Mapped[str] = mapped_column(String(10), default="upload", server_default="upload")  # upload, fetch
    url: Mapped[str] = mapped_column(String(500), default="", server_default="")
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    changed: Mapped[dt.datetime] = When()
    downloads: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # {"have": [parts], "sum": who gave the SHA-256, "release", "patch"}


class LibraryLink(Base):
    """2.6g: a link to one file, for a VM or a Prism Central, that ends after some hours. Only the SHA-256 of its token is kept."""
    __tablename__ = "library_link"
    __table_args__ = (Index("library_link_file", "file"),)
    id: Mapped[str] = Id()
    hash: Mapped[str] = mapped_column(String(64), unique=True)
    file: Mapped[str] = mapped_column(String(32), default="", server_default="")
    build: Mapped[str] = mapped_column(String(32), default="", server_default="")
    until: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    at: Mapped[dt.datetime] = When()
    used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class LibraryBuild(Base):
    """2.6g: one build of a set on a VM, over SSH, with the two files made from it: its script and its runbook (Jerem, 22 December 2026, 14:12)."""
    __tablename__ = "library_build"
    __table_args__ = (Index("library_build_kit", "kit", "system", "at"),)
    id: Mapped[str] = Id()
    kit: Mapped[str] = mapped_column(String(40), default="", server_default="")
    system: Mapped[str] = mapped_column(String(20), default="", server_default="")
    vm: Mapped[str] = mapped_column(String(253), default="", server_default="")
    state: Mapped[str] = mapped_column(String(10), default="running", server_default="running")  # running, good, failed, stopped
    at: Mapped[dt.datetime] = When()
    by: Mapped[str] = mapped_column(Name(), default="", server_default="")
    done: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    task: Mapped[str] = mapped_column(String(32), default="", server_default="")
    script: Mapped[str] = mapped_column(Text, default="", server_default="")
    runbook: Mapped[str] = mapped_column(Text, default="", server_default="")
    log: Mapped[str] = mapped_column(Text, default="", server_default="")
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))  # {"steps": [{step, state, secs, said}], "layout", "hostkey"}


CONTENT += [LibraryFile, LibraryBuild, DevopsTool, AppIcon]
TEMPORARY += [LibraryLink]  # a link lives a few hours


# ---------- 2.7b: what IT Factory changes in NKP

class KubeChange(Base):
    """2.7b: one change of a cluster of NKP, shown as K8S-0012: its nodes, a new pool, an upgrade, a new cluster, the first one (Jerem, 23 December 2026).

    Nothing is written before its last button, or before another person approved where the environment asks for it. No password is kept here: the form
    names the account of the vault. Why, the reason of a refusal and the names of people are encrypted.
    """
    __tablename__ = "kube_change"
    __table_args__ = (Index("kube_change_cluster", "source", "cluster"),)
    id: Mapped[str] = Id()
    num: Mapped[int] = mapped_column(Integer, unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # nodes, pool, upgrade, cluster, first
    title: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(32), default="")  # the management cluster, as Security reads it; empty for the first one
    cluster: Mapped[str] = mapped_column(String(80), default="")
    env: Mapped[str] = mapped_column(String(40), default="")
    who: Mapped[str] = mapped_column(Name(), index=True)
    who_name: Mapped[str] = mapped_column(Sealed("kube_change.who_name"), default="")
    why: Mapped[str] = mapped_column(Sealed("kube_change.why"), default="")
    st: Mapped[str] = mapped_column(String(9), default="wait", index=True)  # wait (approval), planned (a time), running, done, failed, refused, cancelled
    gate: Mapped[bool] = mapped_column(Boolean, default=False)  # another person must approve
    by: Mapped[str] = mapped_column(Name(), default="")  # who answered
    by_name: Mapped[str] = mapped_column(Sealed("kube_change.by_name"), default="")
    by_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Sealed("kube_change.reason"), default="")
    form: Mapped[dict] = mapped_column(Json, default=dict)
    steps: Mapped[list] = mapped_column(Json, default=list)  # [{"t", "more", "st", "say"}]
    info: Mapped[dict] = mapped_column(Json, default=dict)  # the job of the updater, what was made, what is left to do
    start: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # at a time that was chosen
    at: Mapped[dt.datetime] = When()
    done: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


CONTENT += [KubeChange]


class NkpMachine(Base):
    """2.7d: a Linux VM where the program nkp runs, in place of the server of IT Factory (Jerem, 24 December 2026, 08:41 and 09:00).

    IT Factory signs in there with a key of its own, kept sealed here and never shown. One job at a time: job, job_title and lease say which one.
    """
    __tablename__ = "nkp_machine"
    id: Mapped[str] = Id()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    host: Mapped[str] = mapped_column(String(253))
    port: Mapped[int] = mapped_column(Integer, default=22)
    user: Mapped[str] = mapped_column(String(40), default="")
    fp: Mapped[str] = mapped_column(String(100), default="")  # the SSH key of the machine, as the admin accepted it
    key: Mapped[str] = mapped_column(Sealed("nkp_machine.key"), default="")
    pcs: Mapped[list] = mapped_column(Json, default=list)  # the Prism Centrals it works for
    st: Mapped[str] = mapped_column(String(8), default="new", index=True)  # new (being set up), ready, failed, lost
    meta: Mapped[dict] = mapped_column(Json, default=dict)  # {"look": what it has, "progs": {version: [sha, sha, sha]}, "seen": when, "why", "ran": the last jobs}
    job: Mapped[str] = mapped_column(String(32), default="")
    job_title: Mapped[str] = mapped_column(String(300), default="")
    lease: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    by: Mapped[str] = mapped_column(Name(), default="")
    at: Mapped[dt.datetime] = When()


CONTENT += [NkpMachine]


# ---------- 2.7c: live monitoring

class LiveSeries(Base):
    """2.7c: the numbers of one object: a cluster, a host, a datastore or a VM (Jerem, 23 December 2026, 22:15).

    res "m": one row an hour, a point each minute (each 5 minutes for a VM): v is [minute, value, value, ...] again and again, each value a whole
    number, -1 when the source did not say (itfactory/live.py, FIELDS). res "h": one row a day, a point each hour: [hour, the averages, the highest].
    In TEMPORARY with the alerts and the events: not backed up, not moved, and gone after a restore. The next minute writes again.
    """
    __tablename__ = "live_series"
    __table_args__ = (Index("live_series_start", "res", "start"),)
    obj: Mapped[str] = mapped_column(String(140), primary_key=True)
    res: Mapped[str] = mapped_column(String(1), primary_key=True)
    start: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    v: Mapped[list] = mapped_column(ARRAY(Integer), default=list)


class LiveAlert(Base):
    """2.7c: something to look at: an alert of Prism Central, an alarm of vCenter, a failed job of HYCU, or a number above its limit. It ends by itself."""
    __tablename__ = "live_alert"
    __table_args__ = (Index("live_alert_open", "src", "key", unique=True, postgresql_where=text("ended IS NULL")), Index("live_alert_when", "first"), Index("live_alert_obj", "obj"))
    id: Mapped[str] = Id()
    src: Mapped[str] = mapped_column(String(32))  # the component it comes from: a Prism Central, a vCenter, a HYCU
    key: Mapped[str] = mapped_column(String(200))  # the same problem again is the same alert
    by: Mapped[str] = mapped_column(String(12))  # Prism, vCenter, HYCU
    kind: Mapped[str] = mapped_column(String(12))  # said, load, vm, source, backup, target, store
    cl: Mapped[str] = mapped_column(String(32), default="", server_default="")  # the cluster in Components
    obj: Mapped[str] = mapped_column(String(140), default="", server_default="")  # v:<cluster>:<VM>, or h:, s:, c:
    name: Mapped[str] = mapped_column(String(253), default="", server_default="")
    env: Mapped[str] = mapped_column(String(40), default="", server_default="")
    sev: Mapped[str] = mapped_column(String(4))  # crit, warn, info
    title: Mapped[str] = mapped_column(String(300))
    more: Mapped[str] = mapped_column(Text, default="", server_default="")
    first: Mapped[dt.datetime] = When()
    last: Mapped[dt.datetime] = When()
    ended: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    seen_by: Mapped[str] = mapped_column(Sealed("live_alert.seen_by"), default="")  # who said "I am on it"
    seen_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    meta: Mapped[dict] = mapped_column(Json, default=dict, server_default=text("'{}'::jsonb"))


class LiveEvent(Base):
    """2.7c: what happened, as the source tells it: who changed what in Prism Central, the events of vCenter, the jobs of HYCU."""
    __tablename__ = "live_event"
    __table_args__ = (Index("live_event_at", "at"), Index("live_event_obj", "obj", "at"))
    src: Mapped[str] = mapped_column(String(32), primary_key=True)
    ext: Mapped[str] = mapped_column(String(80), primary_key=True)  # its number in the source
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    by: Mapped[str] = mapped_column(String(12))
    what: Mapped[str] = mapped_column(String(300))
    more: Mapped[str] = mapped_column(Text, default="", server_default="")
    who: Mapped[str] = mapped_column(Sealed("live_event.who"), default="")
    name: Mapped[str] = mapped_column(String(253), default="", server_default="")
    obj: Mapped[str] = mapped_column(String(140), default="", server_default="")
    cl: Mapped[str] = mapped_column(String(32), default="", server_default="")
    sev: Mapped[str] = mapped_column(String(4), default="", server_default="")  # crit and warn; empty for the ordinary ones


TEMPORARY += [LiveSeries, LiveAlert, LiveEvent]
