# Data shipped in the image

| File | What | From |
|---|---|---|
| `cloud-init-schema-v1.json` | The JSON schema of cloud-config, read by Check what people paste (`itfactory/lint.py`, 2.3c) | `cloudinit/config/schemas/schema-cloud-config-v1.json` of canonical/cloud-init, branch main, taken on 17 December 2026 (sha256 `53a065ba46aa8646…`). Licence: Apache 2.0 or GPL 3, at your choice (cloud-init's own) |

Nothing here is read from the Internet when IT Factory runs. To take a newer schema: copy the file of a cloud-init release over this one, then run `pytest tests/test_2_3c_lint.py`.
