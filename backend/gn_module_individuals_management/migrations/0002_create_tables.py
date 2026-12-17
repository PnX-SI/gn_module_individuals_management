"""Create tables

Revision ID: 0002_create_tables
Revises: 0001_init_migrations
Create Date: 2026-03-19 15:40:48.398854

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0002_create_tables"
down_revision = "0001_init_module_permissions"
branch_labels = None
depends_on = None

MODULE_CODE = "INDIVIDUALS_MANAGEMENT"
SCHEMA_NAME = "gn_individual"


def upgrade():
    op.create_table(
        "t_tracking_equipments",
        sa.Column(
            "id_tracking_equipment",
            sa.Integer(),
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column(
            "id_nomenclature_equipment_type",
            sa.Integer(),
            sa.ForeignKey("ref_nomenclatures.t_nomenclatures.id_nomenclature"),
            nullable=False,
        ),
        sa.Column(
            "provider_name",
            sa.String(50),
            nullable=True,
        ),
        sa.Column(
            "equipment_code",
            sa.String(50),
            nullable=False,
        ),
        sa.Column(
            "id_referer",
            sa.Integer(),
            sa.ForeignKey("utilisateurs.t_roles.id_role"),
            nullable=True,
        ),
        sa.Column(
            "comment",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "id_digitiser",
            sa.Integer(),
            sa.ForeignKey("utilisateurs.t_roles.id_role"),
            nullable=False,
        ),
        sa.Column(
            "meta_create_date",
            sa.Date(),
            nullable=False,
        ),
        sa.Column(
            "meta_update_date",
            sa.Date(),
            nullable=True,
        ),
        schema=SCHEMA_NAME,
    )

    op.create_table(
        "t_individual_deployments",
        sa.Column(
            "id_deployment",
            sa.Integer(),
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column(
            "id_individual",
            sa.Integer(),
            sa.ForeignKey("gn_monitoring.t_individuals.id_individual"),
            nullable=False,
        ),
        sa.Column(
            "id_nomenclature_deployment_location",
            sa.Integer(),
            sa.ForeignKey("ref_nomenclatures.t_nomenclatures.id_nomenclature"),
            nullable=False,
        ),
        sa.Column(
            "id_tracking_equipment",
            sa.Integer(),
            sa.ForeignKey("gn_individual.t_tracking_equipments.id_tracking_equipment"),
            nullable=False,
        ),
        sa.Column(
            "install_date",
            sa.DateTime(),
            nullable=True,
        ),
        sa.Column(
            "removal_date",
            sa.DateTime(),
            nullable=True,
        ),
        sa.Column(
            "comment",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "id_digitiser",
            sa.Integer(),
            sa.ForeignKey("utilisateurs.t_roles.id_role"),
            nullable=False,
        ),
        sa.Column(
            "meta_create_date",
            sa.DateTime(),
            nullable=False,
        ),
        sa.Column(
            "meta_update_date",
            sa.DateTime(),
            nullable=True,
        ),
        schema=SCHEMA_NAME,
    )

    op.execute(f"""
        CREATE OR REPLACE FUNCTION {SCHEMA_NAME}.set_meta_dates()
        RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                NEW.meta_create_date := NOW();
            ELSIF TG_OP = 'UPDATE' THEN
                NEW.meta_update_date := NOW();
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute(f"""
        CREATE TRIGGER tr_meta_dates_t_tracking_equipments
        BEFORE INSERT OR UPDATE ON {SCHEMA_NAME}.t_tracking_equipments
        FOR EACH ROW
        EXECUTE FUNCTION {SCHEMA_NAME}.set_meta_dates();
    """)

    op.execute(f"""
        CREATE TRIGGER tr_meta_dates_individual_deployments
        BEFORE INSERT OR UPDATE ON {SCHEMA_NAME}.t_individual_deployments
        FOR EACH ROW
        EXECUTE FUNCTION {SCHEMA_NAME}.set_meta_dates();
    """)

    op.execute(f"""
        ALTER TABLE ONLY {SCHEMA_NAME}.t_tracking_equipments
        ADD CONSTRAINT check_t_tracking_equipments_equipment_type
        CHECK (ref_nomenclatures.check_nomenclature_type_by_mnemonique(id_nomenclature_equipment_type, 'TYPE_EQUIPEMENT_SUIVI'::character varying)) NOT VALID;
    """)

    op.execute(f"""
        ALTER TABLE ONLY {SCHEMA_NAME}.t_individual_deployments
        ADD CONSTRAINT check_t_individual_deployments_deployment_location
        CHECK (ref_nomenclatures.check_nomenclature_type_by_mnemonique(id_nomenclature_deployment_location, 'LOC_EQUIPEMENT_SUIVI'::character varying)) NOT VALID;
    """)


def downgrade():
    op.execute(
        f"DROP TRIGGER IF EXISTS tr_meta_dates_t_tracking_equipments ON {SCHEMA_NAME}.t_tracking_equipments;"
    )
    op.execute(
        f"DROP TRIGGER IF EXISTS tr_meta_dates_individual_deployments ON {SCHEMA_NAME}.t_individual_deployments;"
    )
    op.execute(f"DROP FUNCTION IF EXISTS {SCHEMA_NAME}.set_meta_dates();")
    op.drop_table("t_individual_deployments", schema=SCHEMA_NAME, if_exists=True)
    op.drop_table("t_tracking_equipments", schema=SCHEMA_NAME, if_exists=True)
