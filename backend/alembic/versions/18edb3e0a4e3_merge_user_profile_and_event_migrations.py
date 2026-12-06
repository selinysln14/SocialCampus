"""Merge user profile and event migrations

Revision ID: 18edb3e0a4e3
Revises: 89ba0f9daa29, da399802cbb9
Create Date: 2026-12-06 18:45:05.646395

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '18edb3e0a4e3'
down_revision: Union[str, Sequence[str], None] = ('89ba0f9daa29', 'da399802cbb9')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
