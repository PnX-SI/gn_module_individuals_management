"""Insert equipments, individuals and deployments samples data for demo

Individuals-samples demo data.

Revision ID: smpl0002_devices_individuals
Revises: smpl0001_metadata
Create Date: 2026-09-18 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "smpl0002_devices_individuals"
down_revision = "smpl0001_metadata"


def upgrade():
    op.execute(sa.text("""
        INSERT INTO gn_individual.t_tracking_equipments (
            id_nomenclature_equipment_type,
            provider_name,
            equipment_code,
            id_referer,
            comment,
            id_digitiser
        )
        SELECT
            n.id_nomenclature,
            v.provider_name,
            v.equipment_code,
            v.id_referer,
            v.comment,
            v.id_digitiser
        FROM (
            VALUES
                ('GPS', 'Ornitela', '182243', 4, 'Test balise GPS', 4),
                ('GPS', 'Lotek', '18256-9P', 4, 'Test balise GPS/Lotek', 5),
                ('GPS', 'Lotek', '182PO0256ARG', 3, 'Test balise GPS/GSM', 4),
                ('GPS', 'Lotek', '121256-AZ', 4, 'Test balise GPS/Lotek', 5),
                ('GPS', 'Ornitela', '182248', 4, 'Test balise GPS', 4),
                ('GPS', 'Lotek', '182A256ATXG', 3, 'Test balise GPS/GSM', 4),
                ('GSM', 'GSM Provider', '182A289POw', 4, 'Test balise GSM', 6),
                ('GSM', 'GSM Provider', '18256-19Z', 3, 'Test balise GSM/Lotek', 6),
                ('GSM', 'GSM Provider', '182A87ARG', 6, 'Test balise GSM/Ornitela', 4),
                ('GSM', 'GSM Provider', '182A256POX', 4, 'Test balise GSM', 6),
                ('GSM', 'GSM Provider', '18256-9G', 3, 'Test balise GSM/Lotek', 6),
                ('GSM', 'GSM Provider', '182A9P6ARP-6', 6, 'Test balise GSM/Ornitela', 4),
                ('VHF', 'Lotek', '182A25POX5', 6, 'Test balise VHF/UHF', 3),
                ('VHF', 'Ornitela', '210709', 6, 'Test balise VHF', 5),
                ('VHF', 'Ornitela', '210719', 4, 'Test balise VHF/Ornitela', 3),
                ('VHF', 'Lotek', '1887Y56ZA8', 3, 'Test balise VHF/GSM', 6),
                ('VHF', 'Lotek', '182A256ARG', 6, 'Test balise VHF/UHF', 3),
                ('VHF', 'Ornitela', '210710', 6, 'Test balise VHF', 5),     
                ('VHF', 'Ornitela', '210721', 4, 'Test balise VHF/Ornitela', 3),     
                ('VHF', 'Garmin', '182A256POM', 3, 'Test balise VHF/GSM', 6)
        ) AS v(mnemonique, provider_name, equipment_code, id_referer, comment, id_digitiser)
        JOIN ref_nomenclatures.t_nomenclatures n
            ON n.mnemonique = v.mnemonique;
    """))

    # Queen and Kalinka are the 2 inactive bouquetins: they carry a death_date
    # in addition to their birth_year.
    op.execute(sa.text("""
        INSERT INTO gn_monitoring.t_individuals
            (individual_name, cd_nom, id_nomenclature_sex, active, "comment", id_digitiser, additional_data)
        VALUES
            ('Cynthia',     2962,   ref_nomenclatures.get_id_nomenclature('SEXE','2'), TRUE,  'Femelle Tétras pas commode',    4, '{"birth_year": 2020}'),
            ('Clairette',   2962,   ref_nomenclatures.get_id_nomenclature('SEXE','2'), TRUE,  'Magnifique nageuse',            6, '{"birth_year": 2019}'),
            ('Christophe',  2962,   ref_nomenclatures.get_id_nomenclature('SEXE','3'), TRUE,  'Chef de tous les tétras',       4, '{"birth_year": 2018}'),
            ('Tempête',     61098,  ref_nomenclatures.get_id_nomenclature('SEXE','2'), TRUE,  'Bouquetin marqué',              6, '{"birth_year": 2015}'),
            ('Patastrophe', 61098,  ref_nomenclatures.get_id_nomenclature('SEXE','3'), TRUE,  'Bouquetin marqué',              3, '{"birth_year": 2016}'),
            ('Obiwan',      61098,  ref_nomenclatures.get_id_nomenclature('SEXE','3'), TRUE,  'Bouquetin marqué',              4, '{"birth_year": 2017}'),
            ('Evasion',     61098,  ref_nomenclatures.get_id_nomenclature('SEXE','2'), TRUE,  'Bouquetin marqué',              6, '{"birth_year": 2014}'),
            ('Queen',       61098,  ref_nomenclatures.get_id_nomenclature('SEXE','2'), FALSE, 'Bouquetin marqué inactif',      3, '{"birth_year": 2013, "death_date": {"year": 2023, "month": 8, "day": 1}}'),
            ('Quechua',     61098,  ref_nomenclatures.get_id_nomenclature('SEXE','3'), TRUE,  'Bouquetin marqué',              3, '{"birth_year": 2012}'),
            ('Kalinka',     61098,  ref_nomenclatures.get_id_nomenclature('SEXE','2'), FALSE, 'Bouquetin marqué inactif',      4, '{"birth_year": 2011, "death_date": {"year": 2023, "month": 9, "day": 1}}'),
            ('Pavot',       61098,  ref_nomenclatures.get_id_nomenclature('SEXE','3'), TRUE,  'Bouquetin marqué',              4, '{"birth_year": 2019}')
    """))

    op.execute(sa.text("""
        INSERT INTO gn_individual.t_individual_deployments (
            id_individual,
            id_nomenclature_deployment_location,
            id_tracking_equipment,
            install_date,
            removal_date,
            comment,
            id_digitiser
        )
        WITH individuals AS (
            SELECT id_individual, individual_name
            FROM gn_monitoring.t_individuals
        ),
        equipments AS (
            SELECT id_tracking_equipment, equipment_code
            FROM gn_individual.t_tracking_equipments
        ),
        n_loc AS (
            SELECT n.id_nomenclature
            FROM ref_nomenclatures.t_nomenclatures n
            JOIN ref_nomenclatures.bib_nomenclatures_types t ON t.id_type = n.id_type
            WHERE t.mnemonique = 'LOC_EQUIPEMENT_SUIVI' AND n.mnemonique = 'ENCOLURE'
        ),
        data AS (
            SELECT *
            FROM (
                VALUES
                ('Cynthia', '182243', '2024-01-01', '2024-06-01', 'Premier équipement', 4),
                ('Cynthia', '121256-AZ', '2024-06-02', NULL, 'Remplacement GPS', 4),
                ('Clairette', '182A256POX', '2025-03-15', NULL, 'Pose unique', 6),
                ('Christophe', '210709', '2025-02-01', '2026-01-06', 'VHF actif', 4),
                ('Christophe', '182A256ARG', '2026-01-06', NULL, 'Remplacement CHF par GPS', 4),
                ('Tempête', '18256-9G', '2022-01-01', '2023-01-01', 'Ancien dispositif', 6),
                ('Tempête', '210719', '2023-02-01', NULL, 'Dispositif actuel', 6),
                ('Patastrophe', '121256-AZ', '2023-06-01', '2024-01-01', 'Retiré après suivi', 3),
                ('Obiwan', '182A256ARG', '2024-01-10', NULL, 'Suivi GPS', 4),
                ('Evasion', '18256-9G', '2023-03-01', '2023-09-01', 'Premier', 6),
                ('Evasion', '182A9P6ARP-6', '2023-09-02', NULL, 'Remplacement', 6),
                ('Queen', '1887Y56ZA8', '2022-05-01', '2023-05-01', 'Avant désactivation', 3),
                ('Quechua', '182A256POM', '2024-02-20', NULL, 'Suivi classique', 3),
                ('Kalinka', '210710', '2023-01-01', '2023-07-01', 'Retrait été', 4),
                ('Pavot', '210721', '2024-03-01', NULL, 'Nouveau suivi', 4)
            ) AS t(individual_name, equipment_code, install_date, removal_date, comment, id_digitiser)
        )
        SELECT
            i.id_individual,
            n_loc.id_nomenclature,
            dev.id_tracking_equipment,
            d.install_date::timestamp,
            d.removal_date::timestamp,
            d.comment,
            d.id_digitiser
        FROM data d
        JOIN individuals i ON i.individual_name = d.individual_name
        JOIN equipments dev ON dev.equipment_code = d.equipment_code
        CROSS JOIN n_loc
    """))

    # Physical markings: Patastrophe and Evasion (no GPS), Obiwan (with GPS).
    # Each animal: 2 colors per ear (OD, OG) + a colored collar at the neck.
    # Every marking is an equipment of type PLAQUE whose equipment_code is its color,
    # deployed at a location (LOC_EQUIPEMENT_SUIVI).
    markings_data = """
        data AS (
            SELECT * FROM (VALUES
                -- Patastrophe: orange/yellow, green collar (same capture)
                ('Patastrophe', 'PLAQUE', 'OD',       'Orange', '2023-01-15', 3),
                ('Patastrophe', 'PLAQUE', 'OD',       'Jaune',  '2023-01-15', 3),
                ('Patastrophe', 'PLAQUE', 'OG',       'Orange', '2023-01-15', 3),
                ('Patastrophe', 'PLAQUE', 'OG',       'Jaune',  '2023-01-15', 3),
                ('Patastrophe', 'PLAQUE', 'ENCOLURE', 'Vert',   '2023-01-15', 3),
                -- Evasion: purple/red, yellow collar (same capture)
                ('Evasion', 'PLAQUE', 'OD',       'Violet', '2022-11-20', 6),
                ('Evasion', 'PLAQUE', 'OD',       'Rouge',  '2022-11-20', 6),
                ('Evasion', 'PLAQUE', 'OG',       'Violet', '2022-11-20', 6),
                ('Evasion', 'PLAQUE', 'OG',       'Rouge',  '2022-11-20', 6),
                ('Evasion', 'PLAQUE', 'ENCOLURE', 'Jaune',  '2022-11-20', 6),
                -- Obiwan: blue/white, red collar (same capture, same date as GPS deployment)
                ('Obiwan', 'PLAQUE', 'OD',       'Bleu',  '2024-01-10', 4),
                ('Obiwan', 'PLAQUE', 'OD',       'Blanc', '2024-01-10', 4),
                ('Obiwan', 'PLAQUE', 'OG',       'Bleu',  '2024-01-10', 4),
                ('Obiwan', 'PLAQUE', 'OG',       'Blanc', '2024-01-10', 4),
                ('Obiwan', 'PLAQUE', 'ENCOLURE', 'Rouge', '2024-01-10', 4)
            ) AS t(individual_name, type_mnemo, loc_mnemo, equipment_code, install_date, id_digitiser)
        )
    """

    # One equipment per marking. Colors are not unique, so the comment (animal +
    # location + color) identifies each one to link it to its deployment below.
    op.execute(sa.text(f"""
        INSERT INTO gn_individual.t_tracking_equipments (
            id_nomenclature_equipment_type, equipment_code, id_referer, comment, id_digitiser
        )
        WITH
        n_type AS (
            SELECT n.id_nomenclature, n.mnemonique
            FROM ref_nomenclatures.t_nomenclatures n
            JOIN ref_nomenclatures.bib_nomenclatures_types t ON t.id_type = n.id_type
            WHERE t.mnemonique = 'TYPE_EQUIPEMENT_SUIVI'
        ),
        {markings_data}
        SELECT
            nt.id_nomenclature,
            d.equipment_code,
            d.id_digitiser,
            'Marquage ' || d.individual_name || ' ' || d.loc_mnemo || ' ' || d.equipment_code,
            d.id_digitiser
        FROM data d
        JOIN n_type nt ON nt.mnemonique = d.type_mnemo;
    """))

    op.execute(sa.text(f"""
        INSERT INTO gn_individual.t_individual_deployments (
            id_individual,
            id_nomenclature_deployment_location,
            id_tracking_equipment, install_date, id_digitiser
        )
        WITH
        individuals AS (
            SELECT id_individual, individual_name FROM gn_monitoring.t_individuals
        ),
        n_loc AS (
            SELECT n.id_nomenclature, n.mnemonique
            FROM ref_nomenclatures.t_nomenclatures n
            JOIN ref_nomenclatures.bib_nomenclatures_types t ON t.id_type = n.id_type
            WHERE t.mnemonique = 'LOC_EQUIPEMENT_SUIVI'
        ),
        {markings_data}
        SELECT
            i.id_individual,
            nl.id_nomenclature,
            e.id_tracking_equipment,
            d.install_date::timestamp,
            d.id_digitiser
        FROM data d
        JOIN individuals i ON i.individual_name = d.individual_name
        JOIN n_loc nl      ON nl.mnemonique     = d.loc_mnemo
        JOIN gn_individual.t_tracking_equipments e
            ON e.equipment_code = d.equipment_code
            AND e.comment = 'Marquage ' || d.individual_name || ' ' || d.loc_mnemo || ' ' || d.equipment_code;
    """))


def downgrade():
    op.execute(sa.text("""
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'gn_individual' AND table_name = 't_individual_deployments') THEN
        DELETE FROM gn_individual.t_individual_deployments;
    END IF;

    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'gn_individual' AND table_name = 't_tracking_equipments') THEN
        DELETE FROM gn_individual.t_tracking_equipments;
    END IF;

    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'gn_monitoring' AND table_name = 't_individuals') THEN
        DELETE FROM gn_monitoring.t_individuals;
    END IF;
END $$;
    """))
