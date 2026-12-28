"""add full_name to users and normalize email lowercase

Revision ID: c3a8d2f4b1e6
Revises: a7b3c9d1e5f2
Create Date: 2026-12-28 20:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a8d2f4b1e6'
down_revision: Union[str, Sequence[str], None] = 'a7b3c9d1e5f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column('full_name', sa.String(length=100), nullable=True),
    )
    op.execute("UPDATE users SET full_name = username WHERE full_name IS NULL")
    op.execute("UPDATE users SET email = LOWER(TRIM(email))")
    op.alter_column(
        'users',
        'full_name',
        existing_type=sa.String(length=100),
        nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'full_name')
