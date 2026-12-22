"""create wallets table

Revision ID: b4d8e1f0c2a5
Revises: a3c1f9d2b7e4
Create Date: 2026-12-22 16:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b4d8e1f0c2a5'
down_revision: Union[str, Sequence[str], None] = 'a3c1f9d2b7e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'wallets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False),
        sa.Column(
            'initial_balance',
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text('0.00'),
            nullable=False,
        ),
        sa.Column('icon', sa.String(length=50), nullable=True),
        sa.Column('color', sa.String(length=20), nullable=True),
        sa.Column(
            'is_archived',
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "type IN ('cash', 'bank', 'ewallet', 'credit', 'other')",
            name='ck_wallets_type',
        ),
        sa.CheckConstraint(
            'initial_balance >= 0',
            name='ck_wallets_initial_balance_non_negative',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'user_id', name='uq_wallets_id_user'),
        sa.UniqueConstraint('user_id', 'name', name='uq_wallets_user_name'),
    )
    op.create_index(op.f('ix_wallets_user_id'), 'wallets', ['user_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_wallets_user_id'), table_name='wallets')
    op.drop_table('wallets')
