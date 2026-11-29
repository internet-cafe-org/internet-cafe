"""SEC-14: elimina credential_hash de machines.

El equipo se autentica solo con la firma RFC 9421, así que el hash de la
credencial provisional (SEC-05) ya no se usa. El borrado no se puede deshacer:
``downgrade`` recrea la columna vacía y los hashes anteriores no vuelven.

Va después de ST-SEC-03 (9b4e6d2a8c15), que concede ``UPDATE (credential_hash)`` a
svc_machine y svc_admin: al borrar la columna, PostgreSQL retira esos permisos, y
``downgrade`` los vuelve a conceder si los roles existen.

Revision ID: 9b3e6d1f4c82
Revises: 4dfc8356302b
Create Date: 2026-11-23 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9b3e6d1f4c82"
down_revision: str | Sequence[str] | None = "4dfc8356302b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Roles de ST-SEC-03 que actualizaban la columna (ver 9b4e6d2a8c15).
_ROLES_CON_UPDATE = ("svc_machine", "svc_admin")


def upgrade() -> None:
    """Borra la columna ``credential_hash`` y su restricción única."""
    op.drop_constraint("machines_credential_hash_key", "machines", schema="app", type_="unique")
    op.drop_column("machines", "credential_hash", schema="app")


def downgrade() -> None:
    """Recrea la columna vacía, con su restricción única."""
    op.add_column(
        "machines",
        sa.Column("credential_hash", sa.String(length=64), nullable=True),
        schema="app",
    )
    op.create_unique_constraint(
        "machines_credential_hash_key", "machines", ["credential_hash"], schema="app"
    )
    for rol in _ROLES_CON_UPDATE:
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{rol}') THEN
                    GRANT UPDATE (credential_hash) ON TABLE app.machines TO {rol};
                END IF;
            END
            $$;
            """
        )
