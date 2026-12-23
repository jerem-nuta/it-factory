"""A stand-in vCenter for the Web Services API (2.5d): hosts with standard vSwitches, a distributed switch, VMs.

pyVmomi itself runs: its calls reach answer() in place of a server. Each argument and each answer is checked against the types of pyVmomi, as
the API describes them, so a field or a call that does not exist fails here. Nothing here comes from a real vCenter: what it cannot show is how
one takes its time, or words its refusals.

    w = fakevc.World().install(monkeypatch)
    ids = fakevc.components(w, reader)    # a vCenter and vsphere-dmz in Components, read once
"""

import contextlib

from pyVmomi import VmomiSupport, vim, vmodl
from pyVmomi.SoapAdapter import StubAdapterBase

URL, WRITER = "https://vcenter.lab.test", "svc-itf-vc"
INSIDE = ("vSwitchNutanix", "vSwitch-inside")  # with no network card: nothing on them leaves the host


class Stub(StubAdapterBase):
    """What pyVmomi calls in place of the network."""

    def __init__(self, world):
        super().__init__("vim.version.version12")
        self.world = world

    def InvokeAccessor(self, mo, info):  # noqa: N802  the name pyVmomi gives
        """One property of one object."""
        got = self.world.props[mo._moId].get(info.name)
        got = got() if callable(got) and not isinstance(got, type) else got
        if isinstance(got, list):
            got = info.type(got)  # an empty list has no type of its own
        VmomiSupport.CheckField(VmomiSupport.Object(name=info.name, type=info.type, flags=info.flags | VmomiSupport.F_OPTIONAL, version="vim.version.version1"), got)
        return got

    def InvokeMethod(self, mo, info, args):  # noqa: N802
        """One call: its arguments passed the checks of pyVmomi already."""
        return self.world.call(mo, info.name, args)


class World:
    """One vCenter: what it has, and every call that changes it."""

    def __init__(self):
        self.stub, self.props, self.calls, self.n, self.fail, self.login = Stub(self), {}, [], 0, {}, []
        self.no_right: set[str] = set()
        self.down: set[str] = set()
        self.root = self.mo(vim.Folder, "group-d1")
        self.views = self.mo(vim.view.ViewManager, "ViewManager")
        self.clusters, self.hosts, self.dvs, self.vms, self.alone = [], [], [], [], []

    def mo(self, kind, i: str, **props):
        """A managed object, with its properties."""
        self.props[i] = props
        return kind(i, self.stub)

    def store(self, i: str, name: str, kind: str = "VMFS", cap: int = 1000, free: int = 400, shared: bool = True, nas: str = "", ok: bool = True, secret: bool = False):
        """A datastore, its sizes in GiB. secret: the account may not see it. ok: vCenter reaches it."""
        gb = 1 << 30
        x = self.mo(vim.Datastore, i, name=name, info=vim.host.NasDatastoreInfo(name=name, nas=vim.host.NasVolume(type=kind, name=name, capacity=cap * gb, remoteHost=nas, remotePath="/" + name),
                                                                               url="ds:///", freeSpace=free * gb, maxFileSize=0) if nas else vim.host.VmfsDatastoreInfo(name=name, url="ds:///", freeSpace=free * gb, maxFileSize=0))
        self.props[i]["summary"] = (lambda: self._may_not(i)) if secret else vim.Datastore.Summary(name=name, url="ds:///", type=kind, capacity=cap * gb, freeSpace=free * gb, multipleHostAccess=shared, accessible=ok)
        return x

    def _may_not(self, i: str):
        raise vim.fault.NoPermission(msg="Permission to perform this operation was denied.", object=vim.Datastore(i, self.stub), privilegeId="System.Read")

    def lone(self, i: str, name: str, host, stores=()):
        """A host outside every cluster: a ComputeResource of its own."""
        x = self.mo(vim.ComputeResource, i, name=name, host=[host], datastore=list(stores))
        self.alone.append(x)
        return x

    def load(self, host, cores: int, mhz: int, gib: int, cpu: int, mem: int) -> None:
        """What a host has (cores, MHz of one, GiB) and uses (MHz, GiB)."""
        self.props[host._moId]["summary"] = vim.host.Summary(
            host=host, hardware=vim.host.Summary.HardwareSummary(vendor="x", model="y", uuid="u", memorySize=gib << 30, cpuModel="Xeon", cpuMhz=mhz, numCpuPkgs=2, numCpuCores=cores, numCpuThreads=cores * 2, numNics=1, numHBAs=0),
            quickStats=vim.host.Summary.QuickStats(overallCpuUsage=cpu, overallMemoryUsage=mem << 10), overallStatus="green", rebootRequired=False)

    def host(self, i: str, name: str, vss=("vSwitch0",), pgs=(), vmks=()):
        """A host: its vSwitches, its port groups [(name, VLAN, vSwitch)], its VMkernel adapters [(device, port group, address)]."""
        net = {"vss": list(vss), "pgs": [list(g) for g in pgs], "vmks": list(vmks)}
        pn = vim.host.PhysicalNic(key="key-vim.host.PhysicalNic-vmnic0", device="vmnic0", mac="00:50:56:00:00:01", linkSpeed=vim.host.PhysicalNic.LinkSpeedDuplex(speedMb=25000, duplex=True))

        def info():
            return vim.host.NetworkInfo(
                pnic=[pn], vswitch=[vim.host.VirtualSwitch(key="key-" + v, name=v, mtu=1500, pnic=[] if v in INSIDE else [pn.key]) for v in net["vss"]],
                portgroup=[vim.host.PortGroup(key="key-" + g[0], spec=vim.host.PortGroup.Specification(name=g[0], vlanId=g[1], vswitchName=g[2], policy=vim.host.NetworkPolicy())) for g in net["pgs"]],
                vnic=[vim.host.VirtualNic(key="key-" + d, device=d, portgroup=g, spec=vim.host.VirtualNic.Specification(ip=vim.host.IpConfig(ipAddress=a, subnetMask="255.255.255.0"))) for d, g, a in net["vmks"]])

        ns = self.mo(vim.host.NetworkSystem, "networkSystem-" + i, networkInfo=info)
        h = self.mo(vim.HostSystem, i, name=name, network=lambda: self._networks(i, net), configManager=vim.host.ConfigManager(networkSystem=ns),
                    runtime=lambda: vim.host.RuntimeInfo(connectionState="notResponding" if i in self.down else "connected", inMaintenanceMode=False),
                    config=lambda: vim.host.ConfigInfo(network=info()), summary=None, hardware=None)
        self.props["networkSystem-" + i]["net"] = net
        self.hosts.append(h)
        return h

    def _networks(self, host: str, net: dict) -> list:
        out = []
        for g in net["pgs"]:
            i = f"network-{g[0]}"
            self.props[i] = {"name": g[0], "vm": [v for v, h, pg in self.vms if pg == g[0]]}
            out.append(vim.Network(i, self.stub))
        return out

    def cluster(self, i: str, name: str, hosts: list, stores=()):
        """A cluster with its hosts and its datastores."""
        x = self.mo(vim.ClusterComputeResource, i, name=name, host=list(hosts), datastore=list(stores), configurationEx=vim.cluster.ConfigInfoEx(dasConfig=vim.cluster.DasConfigInfo(enabled=True), drsConfig=vim.cluster.DrsConfigInfo(enabled=True)))
        self.clusters.append(x)
        return x

    def switch(self, i: str, name: str, hosts: list, pgs=()):
        """A distributed switch with its port groups [(name, VLAN)]."""
        kind = vim.dvs.VmwareDistributedVirtualSwitch
        members = [vim.dvs.HostMember(config=vim.dvs.HostMember.ConfigInfo(host=h, maxProxySwitchPorts=8, backing=vim.dvs.HostMember.PnicBacking(pnicSpec=[vim.dvs.HostMember.PnicSpec(pnicDevice="vmnic2")]))) for h in hosts]
        x = self.mo(kind, i, name=name, portgroup=lambda: list(self.props[i]["pgs"]), summary=vim.DistributedVirtualSwitch.Summary(name=name, uuid="u", numPorts=8, productInfo=vim.dvs.ProductSpec(version="8.0.0")),
                    config=lambda: kind.ConfigInfo(host=members, maxMtu=9000, uplinkPortPolicy=vim.DistributedVirtualSwitch.NameArrayUplinkPortPolicy(uplinkPortName=["Uplink 1", "Uplink 2"])))
        self.props[i] |= {"pgs": [], "hosts": list(hosts)}
        for g in pgs:
            self._group(i, g[0], vim.dvs.VmwareDistributedVirtualSwitch.VmwarePortConfigPolicy(vlan=vim.dvs.VmwareDistributedVirtualSwitch.VlanIdSpec(vlanId=g[1], inherited=False)))
        self.dvs.append(x)
        return x

    def _group(self, dvs: str, name: str, port) -> None:
        self.n += 1
        i = f"dvportgroup-{self.n}"
        pg = self.mo(vim.dvs.DistributedVirtualPortgroup, i, name=name, key=i, vm=lambda: [v for v, _h, g in self.vms if g == name], host=lambda: self.props[dvs]["hosts"],
                     config=lambda: vim.dvs.DistributedVirtualPortgroup.ConfigInfo(key=i, name=name, numPorts=8, type="earlyBinding", defaultPortConfig=port))
        self.props[i]["dvs"] = dvs
        self.props[dvs]["pgs"].append(pg)

    def vm(self, i: str, name: str, host, pg: str):
        """A VM with one card on a port group."""
        v = self.mo(vim.VirtualMachine, i, name=name, runtime=vim.vm.RuntimeInfo(host=host, connectionState="connected", powerState="poweredOn"))
        self.vms.append((v, host._moId, pg))
        return v

    def names(self, host: str) -> dict[str, int]:
        """The port groups of a host, with their VLAN."""
        return {g[0]: g[1] for g in self.props["networkSystem-" + host]["net"]["pgs"]}

    # ---------- the calls

    def _may(self, right: str) -> None:
        if right in self.no_right:
            raise vim.fault.NoPermission(msg="Permission to perform this operation was denied.", object=self.root, privilegeId=right)

    def _task(self, error=None):
        self.n += 1
        return self.mo(vim.Task, f"task-{self.n}", info=vim.TaskInfo(key=f"task-{self.n}", state="error" if error else "success", error=error, cancelled=False, cancelable=False))

    def call(self, mo, name: str, args: list):
        """What a method does here."""
        i = mo._moId
        if name in ("createContainerView", "CreateContainerView"):
            self.n += 1
            kind = args[1][0]
            rows = [*self.clusters, *self.alone, *self.hosts, *self.dvs, *[v for v, _h, _g in self.vms]]
            return self.mo(vim.view.ContainerView, f"view-{self.n}", view=[x for x in rows if isinstance(x, kind)])
        if name.lower().startswith("destroy") and i.startswith("view-"):
            return None
        if name.lower() == "hasprivilegeonentities":
            return [vim.AuthorizationManager.EntityPrivilege(entity=args[0][0], privAvailability=[vim.AuthorizationManager.PrivilegeAvailability(privId=p, isGranted=p not in self.no_right) for p in args[2]])]
        if name.lower() == "querynetworkhint":
            return []
        self.calls.append((i, name))
        if (i, name) in self.fail:
            raise self.fail.pop((i, name))
        if name.lower() == "addportgroup":
            self._may("Host.Config.Network")
            s, net = args[0], self.props[i]["net"]
            if any(g[0] == s.name for g in net["pgs"]):
                raise vim.fault.AlreadyExists(msg="The specified key, name, or identifier already exists.", name=s.name)
            if s.vswitchName not in net["vss"]:
                raise vmodl.fault.ManagedObjectNotFound(msg="The object has already been deleted or has not been completely created")
            assert s.policy is not None, "a real host refuses a port group with no policy"
            net["pgs"].append([s.name, s.vlanId, s.vswitchName])
            return None
        if name.lower() == "removeportgroup":
            self._may("Host.Config.Network")
            net = self.props[i]["net"]
            net["pgs"] = [g for g in net["pgs"] if g[0] != args[0]]
            return None
        if name.lower().startswith("adddvportgroup") or name.lower().startswith("addportgroups"):
            self._may("DVPortgroup.Create")
            for s in args[0]:
                if any(g.name == s.name for g in self.props[i]["pgs"]):
                    return self._task(vim.fault.DuplicateName(msg="The name already exists.", name=s.name, object=mo))
                self._group(i, s.name, s.defaultPortConfig)
            return self._task()
        if name.lower().startswith("destroy") and i.startswith("dvportgroup-"):
            self._may("DVPortgroup.Delete")
            at = self.props[self.props[i]["dvs"]]
            at["pgs"] = [g for g in at["pgs"] if g._moId != i]
            return self._task()
        raise AssertionError(f"the stand-in vCenter has no {name}")

    # ---------- in place of the real one

    @property
    def content(self):
        """What RetrieveContent gives."""
        return vim.ServiceInstanceContent(
            rootFolder=self.root, viewManager=self.views, about=vim.AboutInfo(name="VMware vCenter Server", version="8.0.3", build="24280767", fullName="x", vendor="x", osType="x", productLineId="vpx", apiType="VirtualCenter", apiVersion="8.0.3.0"),
            authorizationManager=self.mo(vim.AuthorizationManager, "AuthorizationManager"),
            sessionManager=self.mo(vim.SessionManager, "SessionManager", currentSession=vim.UserSession(key="sess", userName="x", fullName="x", locale="en", messageLocale="en")))

    @contextlib.contextmanager
    def connected(self, url, login, password, cas):
        """vcenter.connected."""
        self.login.append(login)
        yield self.content, vim

    def install(self, monkeypatch):
        """Every session of IT Factory on a vCenter comes here."""
        from itfactory import prismnet, vcenter, web
        monkeypatch.setattr(vcenter, "connected", self.connected)
        monkeypatch.setattr(vcenter, "read", self.read)
        monkeypatch.setattr(web, "check_target", lambda url: None)
        monkeypatch.setattr(prismnet, "sleep", lambda s: None)
        return self

    def read(self, url, login, password, cas, step=None) -> dict:
        """vcenter.read: the part REST gives is written here, the rest is read from this stand-in by the code that reads a real one."""
        from itfactory import vcenter
        of = {h._moId: c._moId for c in self.clusters for h in c.host}
        vms = [{"id": v._moId, "name": v.name, "power": "ON", "cpu": 2, "mem": 4 << 30, "host": h, "cluster": of.get(h, ""), "os": "", "nics": [{"net": pg, "mac": "", "ips": []}], "disks": []} for v, h, pg in self.vms]
        got = {"version": "8.0.3", "clusters": [{"id": c._moId, "name": c.name, "dc": "DC1", "ha": True, "drs": True, "hosts": [h._moId for h in c.host]} for c in self.clusters],
               "hosts": [{"id": h._moId, "name": h.name, "cluster": of.get(h._moId, ""), "state": "CONNECTED", "power": "POWERED_ON"} for h in self.hosts], "nets": {}, "vms": vms, "gws": {}}
        return got | {"ws": vcenter.ws_read(url, login, password, cas), "wsErr": "", "took": 0.1, "calls": 1}


def lab_vcenter() -> World:
    """Three hosts of vsphere-dmz and two of angharad (a Nutanix cluster on ESXi): vSwitch0 everywhere, vSwitch1 on two hosts, dvs-prod on the five."""
    w = World()
    base = [("Management Network", 0, "vSwitch0"), ("pg-dmz-160", 160, "vSwitch0")]
    dmz = [w.host(f"host-1{n}", f"esx-dmz-{n}.lab.test", ("vSwitch0", "vSwitch1") if n < 3 else ("vSwitch0",), base, [("vmk0", "Management Network", f"10.68.40.9{n}")]) for n in (1, 2, 3)]
    ang = [w.host(f"host-2{n}", f"angharad-{n}.lab.test", ("vSwitch0", "vSwitchNutanix", "vSwitch-inside"), base, [("vmk0", "Management Network", f"10.68.40.8{n}")]) for n in (1, 2)]
    san = w.store("datastore-1", "san-prod-01", cap=20480, free=2660)
    w.cluster("domain-c8", "vsphere-dmz", dmz, [san, *[w.store(f"datastore-1{n}", f"esx-dmz-{n}-local", cap=446, free=440, shared=False) for n in (1, 2, 3)]])
    w.cluster("domain-c9", "angharad", ang, [w.store("datastore-21", "ctr-esx", "NFS", 9000, 5200, nas="192.168.5.2"), w.store("datastore-22", "ctr-iso", "NFS", 5260, 5200, nas="192.168.5.2")])
    for n, h in enumerate(dmz):
        w.load(h, 32, 2600, 512, 21000 + 9000 * n, 201 + 40 * n)
    for n, h in enumerate(ang):
        w.load(h, 48, 2900, 1024, 41000 + 6000 * n, 690 + 20 * n)
    w.switch("dvs-21", "dvs-prod", [*dmz, *ang], [("dv-web-141", 141)])
    w.vm("vm-31", "dmz-proxy-01", dmz[0], "pg-dmz-160")
    w.vm("vm-32", "dmz-web-01", dmz[1], "dv-web-141")
    return w


def components(admin, acc_read: str) -> dict:
    """The vCenter in Components with its account, vsphere-dmz under it, then one reading; angharad is there already (fakepc.lab)."""
    from itfactory import db, vcenter
    from itfactory.tables import Element
    with db.session() as s:
        vc = Element(name="vcenter", kind="vCenter", meta={"vc": {"url": URL, "acc": acc_read, "env": "", "on": True}})
        s.add(vc)
        s.flush()
        s.add(Element(name="vsphere-dmz", kind="VMware cluster", env="Production", meta={"vc": vc.id, "vcsrc": {"vc": vc.id, "id": "domain-c8"}}))
        ang = s.query(Element).filter(Element.name == "angharad").one_or_none()
        if ang is not None:
            s.add_all([Element(name=f"angharad-{n}", kind="ESXi host", part=ang.id, ips=[f"10.68.40.8{n}"]) for n in (1, 2)])
        s.commit()
        vcenter.run_one(s, vc, "test")
        s.commit()
        return {e.name: e.id for e in s.query(Element)}
