import pytest
from datetime import datetime
from flask import g
from marshmallow import ValidationError
from sqlalchemy import select

from geonature.tests.utils import get_id_nomenclature
from geonature.utils.env import db
from pypnnomenclature.models import TNomenclatures

from gn_module_individuals_management.models import IndividualDeployments, TrackingEquipments
from gn_module_individuals_management.tests.fixtures.equipments import make_equipment
from gn_module_individuals_management.schemas import (
    TrackingEquipmentBaseSchema,
    TrackingEquipmentDetailSchema,
    DeploymentSchema,
)
from gn_module_individuals_management.schemas.individuals import (
    IndividualMapSchema,
    IndividualListSchema,
)


@pytest.mark.usefixtures("temporary_transaction")
class TestTrackingEquipmentBaseSchema:

    # --- validators: None branches  --------------------------

    def test_validate_nomenclature_equipment_type_accepts_none(self, app):
        assert TrackingEquipmentBaseSchema().validate_nomenclature_equipment_type(None) is None

    def test_validate_nomenclature_equipment_type_accepts_valid_id(self, app):
        valid_id = get_id_nomenclature("TYPE_DISPO_SUIVI", "1")
        assert (
            TrackingEquipmentBaseSchema().validate_nomenclature_equipment_type(valid_id)
            == valid_id
        )

    def test_validate_referer_accepts_none(self, app):
        assert TrackingEquipmentBaseSchema().validate_referer(None) is None

    def test_validate_referer_accepts_valid_id(self, app, users):
        user_id = users["admin_user"].id_role
        assert TrackingEquipmentBaseSchema().validate_referer(user_id) == user_id

    def test_get_nomenclature_name_returns_label(self, app, equipments):
        result = TrackingEquipmentBaseSchema().get_nomenclature_name(equipments[0])
        assert result is not None

    def test_get_digitiser_returns_name(self, app, equipments):
        result = TrackingEquipmentBaseSchema().get_digitiser_name(equipments[0])
        assert result is not None

    def test_get_referer_returns_name(self, app, equipments):
        result = TrackingEquipmentBaseSchema().get_referer_name(equipments[0])
        assert result is not None


@pytest.mark.usefixtures("temporary_transaction")
class TestTrackingEquipmentDetailSchema:

    def test_get_nomenclature_name_returns_label(self, app, equipments):
        assert TrackingEquipmentDetailSchema().get_nomenclature_name(equipments[0]) is not None

    def test_get_digitiser_returns_name(self, app, equipments):
        assert TrackingEquipmentDetailSchema().get_digitiser_name(equipments[0]) is not None

    def test_get_referer_returns_name(self, app, equipments):
        assert TrackingEquipmentDetailSchema().get_referer_name(equipments[0]) is not None

    def test_get_deployments_returns_list_with_individual_name(
        self, app, equipment_with_deployment
    ):
        result = TrackingEquipmentDetailSchema().get_deployments(equipment_with_deployment)
        assert isinstance(result, list)
        assert len(result) > 0
        assert result[0]["individual_name"] is not None


@pytest.mark.usefixtures("temporary_transaction")
class TestTrackingEquipmentsPermission:

    # --- has_instance_permission scope 2 -----------------------

    def test_has_instance_permission_scope_2_same_organism_grants_access(
        self, app, users, equipments
    ):
        # associate_user shares admin_user's organism (equipments[0]'s digitiser/referer)
        # but is neither its digitiser nor its referer.
        g.current_user = users["associate_user"]
        assert equipments[0].has_instance_permission(scope=2) is True

    def test_has_instance_permission_scope_2_without_organism_denies_access(
        self, app, users, equipments
    ):
        # stranger_user has no organism: the scope-2 organism check never runs.
        g.current_user = users["stranger_user"]
        assert not equipments[0].has_instance_permission(scope=2)

    # --- filter_by_scope -----------------------------------------

    def test_filter_by_scope_0_returns_no_equipments(self, app, users, equipments):
        query = TrackingEquipments.filter_by_scope(
            select(TrackingEquipments), scope=0, user=users["noright_user"]
        )
        assert db.session.execute(query).scalars().all() == []

    def test_filter_by_scope_1_returns_only_own_equipments(self, app, users, equipments):
        query = TrackingEquipments.filter_by_scope(
            select(TrackingEquipments), scope=1, user=users["self_user"]
        )
        result_ids = {d.id_tracking_equipment for d in db.session.execute(query).scalars()}
        # self_user is digitiser or referer on equipments[1], [2] and [3], but not [0].
        assert result_ids == {
            equipments[1].id_tracking_equipment,
            equipments[2].id_tracking_equipment,
            equipments[3].id_tracking_equipment,
        }

    def test_filter_by_scope_2_extends_to_colleagues(self, app, users, equipments):
        # associate_user shares the fixture equipments' organism but digitised none of them.
        query = TrackingEquipments.filter_by_scope(
            select(TrackingEquipments), scope=2, user=users["associate_user"]
        )
        result_ids = {d.id_tracking_equipment for d in db.session.execute(query).scalars()}
        assert result_ids == {d.id_tracking_equipment for d in equipments}

    def test_filter_by_scope_2_without_organism_behaves_like_scope_1(self, app, users, equipments):
        # stranger_user has no organism, and is neither digitiser nor referer of any equipment.
        query = TrackingEquipments.filter_by_scope(
            select(TrackingEquipments), scope=2, user=users["stranger_user"]
        )
        result = db.session.execute(query).scalars().all()
        assert result == []


@pytest.mark.usefixtures("temporary_transaction")
class TestDeploymentSchema:

    # --- validate_individual --------------------------------

    def test_validate_individual_accepts_valid_id(self, app, individual):
        result = DeploymentSchema().validate_individual(individual.id_individual)
        assert result == individual.id_individual

    def test_validate_individual_rejects_unknown_id(self, app):
        with pytest.raises(ValidationError, match="does not exist"):
            DeploymentSchema().validate_individual(-1)

    # --- validate_tracking_equipment  ---------------------------

    def test_validate_tracking_equipment_rejects_none(self, app):
        """A deployment always deploys an equipment (markings included)."""
        with pytest.raises(ValidationError, match="does not exist"):
            DeploymentSchema().validate_tracking_equipment(None)

    def test_validate_tracking_equipment_accepts_valid_id(self, app, equipment):
        result = DeploymentSchema().validate_tracking_equipment(equipment.id_tracking_equipment)
        assert result == equipment.id_tracking_equipment

    def test_validate_tracking_equipment_rejects_unknown_id(self, app):
        with pytest.raises(ValidationError, match="does not exist"):
            DeploymentSchema().validate_tracking_equipment(-1)

    # --- validate_nomenclature_deployment_location ----------

    def test_validate_nomenclature_deployment_location_rejects_none(self, app):
        with pytest.raises(ValidationError, match="does not exist"):
            DeploymentSchema().validate_nomenclature_deployment_location(None)

    def test_validate_nomenclature_deployment_location_accepts_valid_id(self, app):
        valid_id = get_id_nomenclature("LOC_DISPO_SUIVI", "5")
        result = DeploymentSchema().validate_nomenclature_deployment_location(valid_id)
        assert result == valid_id

    def test_validate_nomenclature_deployment_location_rejects_unknown_id(self, app):
        with pytest.raises(ValidationError, match="does not exist"):
            DeploymentSchema().validate_nomenclature_deployment_location(-1)

    # --- validate_dates -------------------------------------

    def test_validate_dates_rejects_removal_before_install(self, app):
        with pytest.raises(ValidationError):
            DeploymentSchema().validate_dates(
                {
                    "install_date": datetime(2024, 6, 1),
                    "removal_date": datetime(2024, 1, 1),
                }
            )

    def test_validate_dates_accepts_valid_order(self, app):
        DeploymentSchema().validate_dates(
            {
                "install_date": datetime(2024, 1, 1),
                "removal_date": datetime(2024, 6, 1),
            }
        )

    # --- serialization methods --------------------------

    def test_get_tracking_equipment_returns_string(self, app, equipment_with_deployment):
        deployment = equipment_with_deployment.deployments[0]
        result = DeploymentSchema().get_tracking_equipment(deployment)
        assert result is not None

    def test_get_individual_name_returns_name(self, app, equipment_with_deployment):
        deployment = equipment_with_deployment.deployments[0]
        result = DeploymentSchema().get_individual_name(deployment)
        assert result is not None

    def test_dump_nomenclature_deployment_location_returns_nomenclature(
        self, app, equipment_with_deployment
    ):
        deployment = equipment_with_deployment.deployments[0]
        only = [f"+{n}" for n in IndividualDeployments.__nomenclatures__]
        dumped = DeploymentSchema(only=only).dump(deployment)
        assert dumped["nomenclature_deployment_location"]["cd_nomenclature"] == "3"

    def test_get_digitiser_returns_full_name(self, app, equipment_with_deployment):
        deployment = equipment_with_deployment.deployments[0]
        digitiser = deployment.digitiser
        assert DeploymentSchema().get_digitiser(deployment) == (
            f"{digitiser.prenom_role} {digitiser.nom_role}"
        )

    def test_get_deployment_type_name_returns_equipment_type_label(
        self, app, equipment_with_deployment, individual
    ):
        deployment = individual.deployments[0]
        # The deployment type is the type of the deployed equipment (Balise GPS)
        result = DeploymentSchema().get_deployment_type_name(deployment)
        assert result == "Balise GPS"

    def test_get_deployment_location_name_returns_nomenclature_label(
        self, app, equipment_with_deployment, individual
    ):
        deployment = individual.deployments[0]
        # equipment_with_deployment sets id_nomenclature_deployment_location to ENCOLURE
        result = DeploymentSchema().get_deployment_location_name(deployment)
        assert result == "Encolure"

    def test_has_instance_permission_scope_0_always_false(self, app, equipment):
        assert equipment.has_instance_permission(scope=0) is False

    def test_has_instance_permission_scope_3_always_true(self, app, equipment):
        assert equipment.has_instance_permission(scope=3) is True

    def test_has_instance_permission_scope_1_own_equipment(self, app, users, equipments):
        # equipments[2] has self_user as digitiser AND referer → access granted
        g.current_user = users["self_user"]
        assert equipments[2].has_instance_permission(scope=1) is True

    def test_has_instance_permission_scope_1_other_equipment(self, app, users, equipments):
        # equipments[0] has admin_user as digitiser AND referer → self_user denied access
        g.current_user = users["self_user"]
        assert equipments[0].has_instance_permission(scope=1) is False

    def test_deployment_has_instance_permission_scope_0_always_false(self, app, deployment):
        assert deployment.has_instance_permission(scope=0) is False

    def test_deployment_has_instance_permission_scope_3_always_true(self, app, deployment):
        assert deployment.has_instance_permission(scope=3) is True

    def test_deployment_has_instance_permission_scope_1_own_deployment(
        self, app, users, deployment_by_self
    ):
        # deployment_by_self is digitised by self_user → access granted
        g.current_user = users["self_user"]
        assert deployment_by_self.has_instance_permission(scope=1) is True

    def test_deployment_has_instance_permission_scope_1_other_deployment(
        self, app, users, deployment
    ):
        # deployment is digitised by admin_user → self_user denied access
        g.current_user = users["self_user"]
        assert deployment.has_instance_permission(scope=1) is False


# ===========================================================================
# IndividualMapSchema
# ===========================================================================


@pytest.mark.usefixtures("temporary_transaction")
class TestIndividualMapSchema:

    def test_get_taxref_nom_vern_returns_none_when_no_taxon(self, app, individual):
        individual.taxon = None
        result = IndividualMapSchema().get_taxref_nom_vern(individual)
        assert result is None

    def test_get_taxref_nom_vern_returns_string_or_none(self, app, individual):
        # Taxon is loaded via fixture (valid cd_nom).
        # taxref_nom_vern may be None if the taxon has no vernacular name.
        result = IndividualMapSchema().get_taxref_nom_vern(individual)
        assert result is None or isinstance(result, str)

    def test_get_last_observation_date_returns_none_when_no_date(self, app, individual):
        individual.last_obs_date = None
        assert IndividualMapSchema().get_last_observation_date(individual) is None

    def test_get_last_observation_date_format_dd_mm_yyyy(self, app, individual):
        individual.last_obs_date = datetime(2024, 1, 5)
        result = IndividualMapSchema().get_last_observation_date(individual)
        assert result == "05-01-2024"

    def test_get_last_observation_observers_name_returns_value(self, app, individual):
        individual.last_obs_observers = "Alice Martin"
        result = IndividualMapSchema().get_last_observation_observers_name(individual)
        assert result == "Alice Martin"

    def test_get_last_observation_observers_name_can_be_none(self, app, individual):
        individual.last_obs_observers = None
        result = IndividualMapSchema().get_last_observation_observers_name(individual)
        assert result is None


# ===========================================================================
# IndividualListSchema
# ===========================================================================


@pytest.mark.usefixtures("temporary_transaction")
class TestIndividualListSchema:

    def test_get_digitiser_name_returns_none_when_no_digitiser(self, app, individual):
        individual.digitiser = None
        result = IndividualListSchema().get_digitiser_name(individual)
        assert result is None

    def test_get_digitiser_name_returns_full_name(self, app, individual):
        # individual fixture uses admin_user as digitiser (lazy="joined")
        result = IndividualListSchema().get_digitiser_name(individual)
        assert result is not None
        assert isinstance(result, str)

    def test_get_last_observation_date_returns_none_when_no_date(self, app, individual):
        individual.last_obs_date = None
        assert IndividualListSchema().get_last_observation_date(individual) is None

    def test_get_last_observation_date_format_dd_mm_yyyy(self, app, individual):
        individual.last_obs_date = datetime(2024, 6, 15)
        result = IndividualListSchema().get_last_observation_date(individual)
        assert result == "15-06-2024"

    def test_get_last_observation_observers_name_returns_value(self, app, individual):
        individual.last_obs_observers = "Bob Dupont"
        result = IndividualListSchema().get_last_observation_observers_name(individual)
        assert result == "Bob Dupont"

    def test_get_deployed_equipments_returns_empty_dict_without_deployments(self, app, individual):
        assert IndividualListSchema().get_deployed_equipments(individual) == {}

    def test_get_deployed_equipments_includes_markings(self, app, individual):
        """Beacons and physical markings are listed together: the frontend sorts
        them using type_code."""
        marking = make_equipment(
            individual.id_digitiser, cd_equipment_type="5", equipment_code="Vert"
        )
        dep = IndividualDeployments(
            id_individual=individual.id_individual,
            id_tracking_equipment=marking.id_tracking_equipment,
            id_nomenclature_deployment_location=get_id_nomenclature("LOC_DISPO_SUIVI", "1"),
            install_date=datetime(2024, 1, 1),
            id_digitiser=individual.id_digitiser,
        )
        with db.session.begin_nested():
            db.session.add(dep)
            db.session.flush()
        db.session.refresh(individual)
        assert IndividualListSchema().get_deployed_equipments(individual) == {
            "equipment_1": {
                "type_code": "PLAQUE",
                "type_name": "Plaque",
                "location_name": "Oreille droite",
                "code": "Vert",
                "label": "Vert",
            }
        }

    def test_get_deployed_equipments_ignores_removed_deployment(
        self, app, equipment_with_deployment, individual
    ):
        individual.deployments[0].removal_date = datetime(2024, 6, 1)
        assert IndividualListSchema().get_deployed_equipments(individual) == {}

    def test_get_deployed_equipments_returns_label_for_active_equipment(
        self, app, equipments, individual
    ):
        dep = IndividualDeployments(
            id_tracking_equipment=equipments[0].id_tracking_equipment,
            id_individual=individual.id_individual,
            id_nomenclature_deployment_location=get_id_nomenclature("LOC_DISPO_SUIVI", "3"),
            install_date=datetime(2024, 1, 1),
            id_digitiser=individual.id_digitiser,
        )
        with db.session.begin_nested():
            db.session.add(dep)
            db.session.flush()
        db.session.refresh(individual)
        result = IndividualListSchema().get_deployed_equipments(individual)
        assert result == {
            "equipment_1": {
                "type_code": "GPS",
                "type_name": "Balise GPS",
                "location_name": "Encolure",
                "code": equipments[0].equipment_code,
                "label": equipments[0].equipment_label,
            }
        }


# ===========================================================================
# TIndividuals.has_instance_permission
# ===========================================================================


@pytest.mark.usefixtures("temporary_transaction")
class TestTIndividualsPermission:

    def test_scope_0_always_false(self, app, individual):
        assert individual.has_instance_permission(scope=0) is False

    def test_scope_3_always_true(self, app, individual):
        assert individual.has_instance_permission(scope=3) is True

    def test_scope_1_own_individual(self, app, users, individuals):
        # individuals[2] has self_user as digitiser → access granted
        g.current_user = users["self_user"]
        assert individuals[2].has_instance_permission(scope=1) is True

    def test_scope_1_other_individual(self, app, users, individuals):
        # individuals[0] has admin_user as digitiser → self_user denied access
        g.current_user = users["self_user"]
        assert individuals[0].has_instance_permission(scope=1) is False

    def test_scope_2_own_individual_by_role(self, app, users, individuals):
        # scope=2: the digitiser always has access
        g.current_user = users["admin_user"]
        assert individuals[0].has_instance_permission(scope=2) is True

    def test_scope_2_grants_access_when_same_organism(self, app, users, individuals):
        # self_user and admin_user share the same organism in the test fixtures
        # (individuals[0]'s digitiser). has_instance_permission checks
        # `current_user.id_organisme in organism_actors`: access granted even
        # though self_user isn't the digitiser.
        g.current_user = users["self_user"]
        assert individuals[0].has_instance_permission(scope=2) is True
