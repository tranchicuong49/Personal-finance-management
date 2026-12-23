"""create wallet_transfers table

Revision ID: d8f3a1c5e7b9
Revises: c7e2a9b4d1f3
Create Date: 2026-12-23 13:28:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8f3a1c5e7b9'
down_revision: Union[str, Sequence[str], None] = 'c7e2a9b4d1f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'wallet_transfers',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('from_wallet_id', sa.Integer(), nullable=False),
        sa.Column('to_wallet_id', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('transfer_date', sa.Date(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint('amount > 0', name='ck_wallet_transfers_amount_positive'),
        sa.CheckConstraint(
            'from_wallet_id <> to_wallet_id',
            name='ck_wallet_transfers_different_wallets',
        ),
        sa.ForeignKeyConstraint(
            ['from_wallet_id', 'user_id'],
            ['wallets.id', 'wallets.user_id'],
            name='fk_wallet_transfers_from_wallet_user',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['to_wallet_id', 'user_id'],
            ['wallets.id', 'wallets.user_id'],
            name='fk_wallet_transfers_to_wallet_user',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_wallet_transfers_user_id'),
        'wallet_transfers',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_wallet_transfers_from_wallet_id'),
        'wallet_transfers',
        ['from_wallet_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_wallet_transfers_to_wallet_id'),
        'wallet_transfers',
        ['to_wallet_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_wallet_transfers_to_wallet_id'), table_name='wallet_transfers')
    op.drop_index(op.f('ix_wallet_transfers_from_wallet_id'), table_name='wallet_transfers')
    op.drop_index(op.f('ix_wallet_transfers_user_id'), table_name='wallet_transfers')
    op.drop_table('wallet_transfers')
