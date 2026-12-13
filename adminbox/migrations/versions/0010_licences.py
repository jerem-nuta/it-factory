"""1.4: licences and the products they belong to, with the usual products already there.
The component type vCenter is added to the list of types.

Only new tables and one more type name: nothing of 1.3 changes, so a 1.3 backup restores into 1.4 as it is.

Revision ID: 0010
Revises: 0009
"""

import datetime as dt
import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0010'
down_revision = '0009'

# Fixed ids: the same products on every server, so a copy or a restore finds them.
PRODUCTS = [
    ("w22std", "Windows Server 2022 Standard", "Microsoft", "cat", "w2k22ServerStd", "serial", "servers"),
    ("w22dc", "Windows Server 2022 Datacenter", "Microsoft", "cat", "w2k22ServerDc", "serial", "servers"),
    ("w25std", "Windows Server 2025 Standard", "Microsoft", "cat", "w2k25ServerStd", "serial", "servers"),
    ("w25dc", "Windows Server 2025 Datacenter", "Microsoft", "cat", "w2k25ServerDc", "serial", "servers"),
    ("vcenter", "VMware vCenter Server", "Broadcom", "vc", "", "serial", ""),
    ("esxi", "VMware vSphere ESXi", "Broadcom", "vcc", "", "serial", "CPU cores"),
    ("nutanix", "Nutanix Cloud Infrastructure", "Nutanix", "pc", "", "file", "CPU cores"),
]


def upgrade() -> None:
    product = op.create_table(
        'licence_product',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(80), nullable=False, unique=True),
        sa.Column('vendor', sa.String(60), nullable=False),
        sa.Column('rule', sa.String(4), nullable=False),
        sa.Column('cat', sa.String(80), nullable=False),
        sa.Column('type', sa.String(80), nullable=False),
        sa.Column('keep', sa.String(6), nullable=False),
        sa.Column('unit', sa.String(30), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'licence',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('product', sa.String(32), nullable=False, index=True),
        sa.Column('serial', sa.LargeBinary(), nullable=False),
        sa.Column('tail', sa.String(5), nullable=False),
        sa.Column('file_name', sa.LargeBinary(), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('file_data', sa.LargeBinary(), nullable=True),
        sa.Column('qty', sa.String(7), nullable=False),
        sa.Column('end', sa.Date(), nullable=True),
        sa.Column('vc', sa.String(48), nullable=False),
        sa.Column('pc', sa.String(32), nullable=False),
        sa.Column('comps', JSONB(), nullable=False),
        sa.Column('contact', sa.LargeBinary(), nullable=False),
        sa.Column('note', sa.LargeBinary(), nullable=False),
        sa.Column('by', sa.Text(), nullable=False),
        sa.Column('changed', sa.DateTime(timezone=True), nullable=False),
    )
    op.bulk_insert(product, [{"id": i, "name": n, "vendor": v, "rule": r, "cat": c, "type": "", "keep": k, "unit": u, "changed": dt.datetime.now(dt.timezone.utc)}
                             for i, n, v, r, c, k, u in PRODUCTS])
    # vCenter joins the component types, under Management, where an admin already changed the list
    c = op.get_bind()
    row = c.execute(sa.text("SELECT value FROM setting WHERE key = 'names.type'")).scalar()
    if row is not None and "vCenter" not in row.get("items", []):
        row["items"] = [*row.get("items", []), "vCenter"]
        if "Management" in row.get("mains", []):
            row["map"] = {**row.get("map", {}), "vCenter": "Management"}
        c.execute(sa.text("UPDATE setting SET value = CAST(:v AS jsonb) WHERE key = 'names.type'"), {"v": json.dumps(row)})


def downgrade() -> None:
    op.drop_table('licence')
    op.drop_table('licence_product')
