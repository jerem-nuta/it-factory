"""encrypt user names, the names and text that mention people, and documents; Activity search by fingerprints

Revision ID: 0004
Revises: 0003

User names become AES-SIV tokens (the same name always gives the same token, so lookups still work).
Display names, Activity text, project history, links, files, API calls, certificates and requests become AES-256-GCM.
There is no way back: restore a backup made before the update to return to 1.2.0.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

from strongbox import crypto

revision = '0004'
down_revision = '0003'

# frozen here: later changes to tables.py must not change what this step did
SEALED = {'person': ['name'], 'session': ['name'], 'audit': ['target', 'detail'], 'account': ['seen_note'], 'project_log': ['text'],
          'project_link': ['name', 'url'], 'project_file': ['name'], 'api_call': ['result', 'req', 'resp'], 'cert_request': ['csr'], 'certificate': ['pem']}
NAMES = {'person': ['id'], 'session': ['person'], 'login_attempt': ['key'], 'audit': ['who'], 'account': ['name'], 'personal_secret': ['owner'],
         'cert_request': ['who'], 'subnet': ['person'], 'ip_address': ['owner'], 'api_environment': ['owner'], 'api_form': ['owner'],
         'api_call': ['by', 'account'], 'access_request': ['who', 'by'], 'project': ['owner_user', 'admin'], 'project_log': ['by'],
         'project_request': ['who', 'by'], 'project_link': ['by'], 'project_file': ['by']}
KEYS = {'session': 'token'}  # primary key of each table; "id" for the others
BATCH = 1000


def _rows(c, query):
    r = c.execute(sa.text(query).execution_options(stream_results=True, yield_per=BATCH))  # on the statement only: the connection is shared
    while batch := r.fetchmany(BATCH):
        yield from batch


def upgrade() -> None:
    c, box = op.get_bind(), crypto.box()
    # 1. Activity search: fingerprints, made while the text can still be read
    op.add_column('audit', sa.Column('words', ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'::text[]")))
    todo = [{"i": i, "w": box.words(who, action, target, detail, ip)} for i, who, action, target, detail, ip in _rows(c, "SELECT id, who, action, target, detail, ip FROM audit")]
    for n in range(0, len(todo), BATCH):
        c.execute(sa.text("UPDATE audit SET words = :w WHERE id = :i"), todo[n:n + BATCH])
    op.alter_column('audit', 'words', server_default=None)
    op.create_index('audit_words', 'audit', ['words'], postgresql_using='gin')
    # 2. text that may mention people, and documents: AES-256-GCM, tied to the table and column
    for table, cols in SEALED.items():
        key = KEYS.get(table, 'id')
        for col in cols:
            new = col + '_sealed'
            op.add_column(table, sa.Column(new, sa.LargeBinary(), nullable=True))
            todo = [{"k": k, "v": box.seal(v, f"{table}.{col}")} for k, v in _rows(c, f'SELECT "{key}", "{col}" FROM "{table}"') if v is not None]
            for n in range(0, len(todo), BATCH):
                c.execute(sa.text(f'UPDATE "{table}" SET "{new}" = :v WHERE "{key}" = :k'), todo[n:n + BATCH])
            op.drop_column(table, col)
            op.alter_column(table, new, new_column_name=col, nullable=False)
    # 3. project files, each tied to its own record
    todo = [{"k": k, "v": box.seal_bytes(v, f"project file:{k}")} for k, v in _rows(c, "SELECT id, data FROM project_file")]
    for n in range(0, len(todo), BATCH):
        c.execute(sa.text("UPDATE project_file SET data = :v WHERE id = :k"), todo[n:n + BATCH])
    # 4. user names: the same name gives the same token, so each distinct name is changed in one statement
    for table, cols in NAMES.items():
        for col in cols:
            op.alter_column(table, col, type_=sa.Text())
            for (v,) in c.execute(sa.text(f'SELECT DISTINCT "{col}" FROM "{table}" WHERE "{col}" <> \'\' AND "{col}" NOT LIKE \'n1.%\'')).all():
                c.execute(sa.text(f'UPDATE "{table}" SET "{col}" = :new WHERE "{col}" = :old'), {"new": box.name(v), "old": v})
    for k, past in c.execute(sa.text("SELECT id, past FROM project WHERE past <> '[]'::jsonb")).all():
        c.execute(sa.text("UPDATE project SET past = CAST(:p AS jsonb) WHERE id = :k"), {"k": k, "p": __import__('json').dumps([box.name(x) for x in past])})


def downgrade() -> None:
    raise RuntimeError("Encrypted content cannot be turned back into plain text. Restore a backup made before the update.")
