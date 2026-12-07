"""Record seller declared surplus and its ordering window."""

from alembic import op
import sqlalchemy as sa

revision = "c42e9a7d0312"
down_revision = "b734ab90c221"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("dishes", sa.Column("is_surplus", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("dishes", sa.Column("prepared_at", sa.DateTime(timezone=True)))
    op.add_column("dishes", sa.Column("order_by", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("dishes", "order_by")
    op.drop_column("dishes", "prepared_at")
    op.drop_column("dishes", "is_surplus")
