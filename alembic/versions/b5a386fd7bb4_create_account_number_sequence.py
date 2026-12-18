"""create account number sequence

Revision ID: b5a386fd7bb4
Revises: 603467c37e97
Create Date: 2026-12-14 15:02:03.438883

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b5a386fd7bb4'
down_revision: Union[str, Sequence[str], None] = '603467c37e97'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE account_number_seq START WITH 1 INCREMENT BY 1;")


def downgrade() -> None:
    op.execute("DROP SEQUENCE account_number_seq;")
