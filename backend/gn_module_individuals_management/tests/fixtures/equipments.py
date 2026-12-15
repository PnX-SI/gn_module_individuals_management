import datetime as dt
import pytest
from sqlalchemy import func, select

from geonature.tests.fixtures import *
from geonature.utils.env import db
from geonature.tests.utils import get_id_nomenclature

from gn_module_individuals_management.models import TrackingEquipments

equipments_example = [
    (
        ("TYPE_DISPO_SUIVI", 1),
        "Ornitela",
        "Balise 56",
        dt.date(2023, 1, 1),
        dt.date(2023, 12, 31),
        "admin_user",
        "admin_user",
        "commentaire test",
    ),
    (
        ("TYPE_DISPO_SUIVI", 2),
        "Lotek",
        "Balise 57",
        dt.date(2023, 1, 1),
        dt.date(2023, 12, 31),
        "self_user",
        "admin_user",
        "commentaire test",
    ),
    (
        ("TYPE_DISPO_SUIVI", 3),
        "Vifly",
        "Balise 58",
        dt.date(2023, 1, 1),
        dt.date(2023, 12, 31),
        "self_user",
        "self_user",
        "commentaire test",
    ),
    (
        ("TYPE_DISPO_SUIVI", 4),
        "Ornitela",
        "Balise 59",
        dt.date(2023, 1, 1),
        dt.date(2023, 12, 31),
        "admin_user",
        "self_user",
        "commentaire test",
    ),
]


@pytest.fixture
def equipments(users):
    db_equipments = []

    for (
        nomenclature,
        provider_name,
        equipment_code,
        meta_create_date,
        meta_update_date,
        id_digitiser,
        id_referer,
        comment,
    ) in equipments_example:
        id_nomenclature_equipment_type = get_id_nomenclature(
            nomenclature_type_mnemonique=nomenclature[0], cd_nomenclature=str(nomenclature[1])
        )
        db_equipments.append(
            TrackingEquipments(
                id_nomenclature_equipment_type=id_nomenclature_equipment_type,
                provider_name=provider_name,
                equipment_code=equipment_code,
                meta_create_date=meta_create_date,
                meta_update_date=meta_update_date,
                id_digitiser=users[id_digitiser].id_role,
                id_referer=users[id_referer].id_role,
                comment=comment,
            )
        )
    # Insertion des individus dans la base de données
    with db.session.begin_nested():
        db.session.add_all(db_equipments)
        db.session.flush()
    return db_equipments


@pytest.fixture
def equipment(users):
    next_id = (
        db.session.scalar(
            select(func.coalesce(func.max(TrackingEquipments.id_tracking_equipment), 0))
        )
        + 1
    )
    with db.session.begin_nested():
        instance = TrackingEquipments(
            id_tracking_equipment=next_id,
            id_nomenclature_equipment_type=get_id_nomenclature(
                nomenclature_type_mnemonique="TYPE_DISPO_SUIVI", cd_nomenclature="1"
            ),
            equipment_code=f"Balise test {next_id}",
            id_digitiser=users["admin_user"].id_role,
            id_referer=users["admin_user"].id_role,
        )
        db.session.add(instance)
        db.session.flush()
    return instance


def make_equipment(
    id_digitiser, cd_equipment_type="1", equipment_code="Equipement test", **kwargs
):
    """Create a tracking equipment. cd_equipment_type is a TYPE_DISPO_SUIVI
    cd_nomenclature: 1-4 are beacons (GPS, GSM, Argos, VHF), 5-8 physical
    markings (plaque, bague, peinture, décoloration)."""
    instance = TrackingEquipments(
        id_nomenclature_equipment_type=get_id_nomenclature(
            nomenclature_type_mnemonique="TYPE_DISPO_SUIVI", cd_nomenclature=cd_equipment_type
        ),
        equipment_code=equipment_code,
        id_digitiser=id_digitiser,
        **kwargs,
    )
    with db.session.begin_nested():
        db.session.add(instance)
        db.session.flush()
    return instance
