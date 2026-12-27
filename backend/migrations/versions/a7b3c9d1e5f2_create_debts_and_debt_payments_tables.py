"""create debts and debt_payments tables

Revision ID: a7b3c9d1e5f2
Revises: f2c8d5e1a9b4
Create Date: 2026-12-27 22:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7b3c9d1e5f2'
down_revision: Union[str, Sequence[str], None] = 'f2c8d5e1a9b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'debts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('wallet_id', sa.Integer(), nullable=True),
        sa.Column('person_name', sa.String(length=100), nullable=False),
        sa.Column('type', sa.String(length=10), nullable=False),
        sa.Column('principal_amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column(
            'status',
            sa.String(length=15),
            server_default=sa.text("'ongoing'"),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint("type IN ('lend', 'borrow')", name='ck_debts_type'),
        sa.CheckConstraint(
            'principal_amount > 0',
            name='ck_debts_principal_amount_positive',
        ),
        sa.CheckConstraint("status IN ('ongoing', 'settled')", name='ck_debts_status'),
        sa.CheckConstraint(
            'due_date IS NULL OR due_date >= start_date',
            name='ck_debts_date_range',
        ),
        sa.ForeignKeyConstraint(
            ['wallet_id', 'user_id'],
            ['wallets.id', 'wallets.user_id'],
            name='fk_debts_wallet_user',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'user_id', name='uq_debts_id_user'),
    )
    op.create_index(op.f('ix_debts_user_id'), 'debts', ['user_id'], unique=False)

    op.create_table(
        'debt_payments',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('debt_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('wallet_id', sa.Integer(), nullable=True),
        sa.Column('amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('payment_date', sa.Date(), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint('amount > 0', name='ck_debt_payments_amount_positive'),
        sa.ForeignKeyConstraint(
            ['debt_id', 'user_id'],
            ['debts.id', 'debts.user_id'],
            name='fk_debt_payments_debt_user',
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['wallet_id', 'user_id'],
            ['wallets.id', 'wallets.user_id'],
            name='fk_debt_payments_wallet_user',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_debt_payments_debt_id'),
        'debt_payments',
        ['debt_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_debt_payments_user_id'),
        'debt_payments',
        ['user_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_debt_payments_user_id'), table_name='debt_payments')
    op.drop_index(op.f('ix_debt_payments_debt_id'), table_name='debt_payments')
    op.drop_table('debt_payments')
    op.drop_index(op.f('ix_debts_user_id'), table_name='debts')
    op.drop_table('debts')
