"""1.8b: the command `itfactory host` prints the address chosen in General settings, so scripts follow it."""
from itfactory import __main__ as cli, config, db
from itfactory.core import put_setting


def test_host_command_prints_the_address_of_the_settings(capsys):
    cli.host(None)
    assert capsys.readouterr().out.strip() == config.HOST
    with db.session() as s:
        put_setting(s, "host", {"name": "vault.lab.example"})
        s.commit()
    cli.host(None)
    assert capsys.readouterr().out.strip() == "vault.lab.example"
