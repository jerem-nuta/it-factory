"""2.5d: the operating system of each VM as tags (Jerem, 18 December 19:56: "tag them with their os type family Microsoft or Linux ... and
eventualy the version Windows 11, Windows 2022, RedHat 6, Red Hat 8, rocky linux")."""

import pytest

from itfactory import osname


@pytest.mark.parametrize("text,want", [
    # Nutanix Guest Tools
    ("windows:64:WindowsServer2008R2Standard", ("Microsoft", "Windows 2008 R2")), ("windows:64:Windows Server 2022 Standard", ("Microsoft", "Windows 2022")),
    ("windows:64:Windows7Professional", ("Microsoft", "Windows 7")), ("windows:64:Windows11Enterprise", ("Microsoft", "Windows 11")), ("windows:64:", ("Microsoft", "")),
    ("linux:64:Rocky Linux-9.4", ("Linux", "Rocky Linux 9")), ("linux:64:CentOS Linux release 7.9.2009 (Core)", ("Linux", "CentOS 7")), ("linux:64:Red Hat Enterprise Linux 8.10 (Ootpa)", ("Linux", "Red Hat 8")),
    ("linux:64:Ubuntu-22.04", ("Linux", "Ubuntu 22.04")), ("linux:64:", ("Linux", "")), ("linux:64:rhel-6.10", ("Linux", "Red Hat 6")),
    # VMware Tools
    ("Red Hat Enterprise Linux 8 (64-bit)", ("Linux", "Red Hat 8")), ("Microsoft Windows Server 2022 (64-bit)", ("Microsoft", "Windows 2022")), ("Microsoft Windows 11 (64-bit)", ("Microsoft", "Windows 11")),
    ("Rocky Linux (64-bit)", ("Linux", "Rocky Linux")), ("Ubuntu Linux (64-bit)", ("Linux", "Ubuntu")), ("SUSE Linux Enterprise 15 (64-bit)", ("Linux", "SUSE 15")), ("Debian GNU/Linux 12 (64-bit)", ("Linux", "Debian 12")),
    ("Oracle Linux 9 (64-bit)", ("Linux", "Oracle Linux 9")), ("Other 5.x or later Linux (64-bit)", ("Linux", "")), ("Microsoft Windows Server 2012 (64-bit)", ("Microsoft", "Windows 2012")),
    ("FreeBSD 13 or later versions (64-bit)", ("", "FreeBSD 13")), ("VMware Photon OS (64-bit)", ("Linux", "Photon OS")), ("Amazon Linux 2 (64-bit)", ("Linux", "Amazon Linux 2")),
    # the system of a VM as vCenter keeps it: some names came before the product had its own
    ("RHEL_8_64", ("Linux", "Red Hat 8")), ("RHEL_6", ("Linux", "Red Hat 6")), ("ROCKYLINUX_64", ("Linux", "Rocky Linux")), ("ROCKY_9_64", ("Linux", "Rocky Linux 9")), ("WINDOWS_9_SERVER_64", ("Microsoft", "Windows 2016")),
    ("WINDOWS_9_64", ("Microsoft", "Windows 10")), ("WINDOWS_SERVER_2019", ("Microsoft", "Windows 2019")), ("WINDOWS_SERVER_2021", ("Microsoft", "Windows 2022")), ("WINDOWS_11_64", ("Microsoft", "Windows 11")),
    ("WINDOWS_8_SERVER_64", ("Microsoft", "Windows 2012")), ("WIN_NET_ENTERPRISE_64", ("Microsoft", "Windows 2003")), ("windows2019srvNext_64Guest", ("Microsoft", "Windows 2022")),
    ("windows2022srvNext_64Guest", ("Microsoft", "Windows 2025")), ("ubuntu64Guest", ("Linux", "Ubuntu")), ("sles15_64Guest", ("Linux", "SUSE 15")), ("OTHER_5X_LINUX_64", ("Linux", "")),
    ("ORACLE_LINUX_8_64", ("Linux", "Oracle Linux 8")), ("CENTOS_64", ("Linux", "CentOS")), ("SOLARIS_11_64", ("", "Solaris 11")), ("DARWIN_23_64", ("", "macOS")),
    ("OTHER_64", ("", "")), ("", ("", "")), ("Unknown", ("", "")),
])
def test_one_name_for_each_way_to_write_it(text, want):
    assert osname.of(text) == want
    assert all(osname.known(t) for t in osname.tags(text))


def test_the_family_said_apart():
    assert osname.of("Server 2022", "WINDOWS") == ("Microsoft", "Windows 2022") and osname.of("", "LINUX") == ("Linux", "")
    assert not osname.known("Production") and not osname.known("Windows team") and not osname.known("Red Hat subscriptions")
