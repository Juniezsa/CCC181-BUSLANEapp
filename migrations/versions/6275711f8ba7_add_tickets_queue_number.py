"""add tickets.queue_number

Revision ID: 6275711f8ba7
Revises: c8fac74715f6
Create Date: 2026-12-11 17:27:22.523429

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6275711f8ba7'
down_revision = 'c8fac74715f6'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('tickets', sa.Column('queue_number', sa.Integer(), server_default='1', nullable=False))

    # Backfill existing tickets with sequential numbers per (service, origin, destination)
    op.execute("""
        WITH numbered AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY service_id, origin_id, destination_id
                       ORDER BY created_at, id
                   ) AS qnum
            FROM tickets
        )
        UPDATE tickets
        SET queue_number = numbered.qnum
        FROM numbered
        WHERE tickets.id = numbered.id
    """)

    with op.batch_alter_table('tickets', schema=None) as batch_op:
        batch_op.create_check_constraint('ck_tickets_queue_number', 'queue_number > 0')
        batch_op.create_unique_constraint(
            'uq_tickets_queue_number',
            ['service_id', 'origin_id', 'destination_id', 'queue_number'],
        )


def downgrade():
    with op.batch_alter_table('tickets', schema=None) as batch_op:
        batch_op.drop_constraint('uq_tickets_queue_number', type_='unique')
        batch_op.drop_constraint('ck_tickets_queue_number', type_='check')
        batch_op.drop_column('queue_number')
