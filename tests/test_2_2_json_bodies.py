"""2.2: a JSON body may close two objects at once, as Prism's API explorer writes it ("...true}}").

1.9b refused every "}}" left once the placeholders were read, so a compact nested body, such as a Flow policy,
could not be saved. A broken placeholder is still refused: "{{" left open, or a name closed by "}}" ({app}}).
"""

import pytest

from itfactory import automation
from itfactory.net import Refused

FIELDS = [{"id": "app", "kind": "text", "label": "Application"}]


def step(body: str) -> dict:
    return {"on": True, "when": "approved", "steps": [{"how": "http", "base": "https://pc.lab.test:9440", "auth": "none", "method": "POST",
                                                      "path": "/api/microseg/v4.0/config/policies", "body": body}]}


def test_a_nested_body_that_closes_two_objects_is_kept():
    body = '{"name": "app-{{app}}", "rules": [{"type": "APPLICATION", "spec": {"srcAllowSpec": "ALL", "isAllProtocolAllowed": true}}]}'
    assert automation.clean(step(body), FIELDS)["steps"][0]["body"] == body


@pytest.mark.parametrize("body", ['{"name": "{app}}"}', '{"name": "{{app}"}', '{"name": "{{ app }"}', '{"name": "{ app.part }}"}'])
def test_a_broken_placeholder_is_still_refused(body):
    with pytest.raises(Refused, match="not closed or not valid"):
        automation.clean(step(body), FIELDS)
