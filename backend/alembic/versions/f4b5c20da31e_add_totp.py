"""Add encrypted TOTP enrollment and replay protection."""

import sqlalchemy as sa
from alembic import op

revision = "f4b5c20da31e"
down_revision = "3e307fed9ee6"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("totp_secret", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("totp_last_step", sa.BigInteger(), nullable=True))
    op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))


def downgrade():
    op.drop_column("users", "token_version")
    op.drop_column("users", "totp_last_step")
    op.drop_column("users", "totp_secret")
