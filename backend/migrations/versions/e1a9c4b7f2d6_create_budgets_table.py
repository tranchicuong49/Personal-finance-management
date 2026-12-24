"""create budgets table

Revision ID: e1a9c4b7f2d6
Revises: d8f3a1c5e7b9
Create Date: 2026-12-24 08:18:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e1a9c4b7f2d6'
down_revision: Union[str, Sequence[str], None] = 'd8f3a1c5e7b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'budgets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column(
            'category_type',
            sa.String(length=10),
            server_default=sa.text("'expense'"),
            nullable=False,
        ),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('month', sa.Integer(), nullable=False),
        sa.Column('limit_amount', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category_type = 'expense'",
            name='ck_budgets_category_type_expense',
        ),
        sa.CheckConstraint(
            'limit_amount > 0',
            name='ck_budgets_limit_amount_positive',
        ),
        sa.CheckConstraint(
            'year >= 1900 AND year <= 2100',
            name='ck_budgets_year_range',
        ),
        sa.CheckConstraint(
            'month >= 1 AND month <= 12',
            name='ck_budgets_month_range',
        ),
        sa.ForeignKeyConstraint(
            ['category_id', 'user_id', 'category_type'],
            ['categories.id', 'categories.user_id', 'categories.type'],
            name='fk_budgets_category_user_type',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id',
            'category_id',
            'year',
            'month',
            name='uq_budgets_user_category_year_month',
        ),
    )
    op.create_index(op.f('ix_budgets_user_id'), 'budgets', ['user_id'], unique=False)
    op.create_index(
        op.f('ix_budgets_category_id'),
        'budgets',
        ['category_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_budgets_category_id'), table_name='budgets')
    op.drop_index(op.f('ix_budgets_user_id'), table_name='budgets')
    op.drop_table('budgets')
