"""add wallet_id to transactions

Revision ID: c7e2a9b4d1f3
Revises: b4d8e1f0c2a5
Create Date: 2026-12-22 21:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7e2a9b4d1f3'
down_revision: Union[str, Sequence[str], None] = 'b4d8e1f0c2a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('transactions', sa.Column('wallet_id', sa.Integer(), nullable=True))
    op.create_index(
        op.f('ix_transactions_wallet_id'),
        'transactions',
        ['wallet_id'],
        unique=False,
    )
    op.create_foreign_key(
        'fk_transactions_wallet_user',
        'transactions',
        'wallets',
        ['wallet_id', 'user_id'],
        ['id', 'user_id'],
        ondelete='RESTRICT',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_transactions_wallet_user', 'transactions', type_='foreignkey')
    op.drop_index(op.f('ix_transactions_wallet_id'), table_name='transactions')
    op.drop_column('transactions', 'wallet_id')
