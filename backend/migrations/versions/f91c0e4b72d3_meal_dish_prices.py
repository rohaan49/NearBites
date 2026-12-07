"""Store a price for each meal-plan dish."""
from alembic import op
import sqlalchemy as sa

revision = "f91c0e4b72d3"
down_revision = "e87c42b9a101"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("meal_plans", sa.Column("dish_prices", sa.JSON(), nullable=True))

def downgrade():
    op.drop_column("meal_plans", "dish_prices")
