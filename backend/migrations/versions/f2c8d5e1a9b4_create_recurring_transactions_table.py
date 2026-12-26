"""create recurring_transactions table and add recurring_id to transactions

Revision ID: f2c8d5e1a9b4
Revises: e1a9c4b7f2d6
Create Date: 2026-12-26 08:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f2c8d5e1a9b4'
down_revision: Union[str, Sequence[str], None] = 'e1a9c4b7f2d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'recurring_transactions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column('wallet_id', sa.Integer(), nullable=True),
        sa.Column('amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('type', sa.String(length=10), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('frequency', sa.String(length=10), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('next_run_date', sa.Date(), nullable=False),
        sa.Column('last_run_date', sa.Date(), nullable=True),
        sa.Column(
            'is_active',
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            'amount > 0',
            name='ck_recurring_transactions_amount_positive',
        ),
        sa.CheckConstraint(
            "type IN ('income', 'expense')",
            name='ck_recurring_transactions_type',
        ),
        sa.CheckConstraint(
            "frequency IN ('daily', 'weekly', 'monthly', 'yearly')",
            name='ck_recurring_transactions_frequency',
        ),
        sa.CheckConstraint(
            'end_date IS NULL OR end_date >= start_date',
            name='ck_recurring_transactions_date_range',
        ),
        sa.ForeignKeyConstraint(
            ['category_id', 'user_id', 'type'],
            ['categories.id', 'categories.user_id', 'categories.type'],
            name='fk_recurring_transactions_category_user_type',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['wallet_id', 'user_id'],
            ['wallets.id', 'wallets.user_id'],
            name='fk_recurring_transactions_wallet_user',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_recurring_transactions_user_id'),
        'recurring_transactions',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_recurring_transactions_next_run_date'),
        'recurring_transactions',
        ['next_run_date'],
        unique=False,
    )

    op.add_column('transactions', sa.Column('recurring_id', sa.Integer(), nullable=True))
    op.create_index(
        op.f('ix_transactions_recurring_id'),
        'transactions',
        ['recurring_id'],
        unique=False,
    )
    op.create_foreign_key(
        'fk_transactions_recurring_id',
        'transactions',
        'recurring_transactions',
        ['recurring_id'],
        ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_transactions_recurring_id', 'transactions', type_='foreignkey')
    op.drop_index(op.f('ix_transactions_recurring_id'), table_name='transactions')
    op.drop_column('transactions', 'recurring_id')

    op.drop_index(
        op.f('ix_recurring_transactions_next_run_date'),
        table_name='recurring_transactions',
    )
    op.drop_index(
        op.f('ix_recurring_transactions_user_id'),
        table_name='recurring_transactions',
    )
    op.drop_table('recurring_transactions')
