"""Track deduplicated kitchen profile visits."""

from alembic import op
import sqlalchemy as sa

revision = "e87c42b9a101"
down_revision = "c42e9a7d0312"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kitchen_visits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("kitchen_id", sa.String(length=36), sa.ForeignKey("kitchens.id"), nullable=False),
        sa.Column("buyer_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("visitor_key", sa.String(length=64), nullable=False),
        sa.Column("visit_day", sa.Date(), nullable=False),
        sa.Column("visited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("kitchen_id", "visitor_key", "visit_day"),
    )
    op.create_index("ix_kitchen_visits_kitchen_at", "kitchen_visits", ["kitchen_id", "visited_at"])


def downgrade() -> None:
    op.drop_index("ix_kitchen_visits_kitchen_at", table_name="kitchen_visits")
    op.drop_table("kitchen_visits")
