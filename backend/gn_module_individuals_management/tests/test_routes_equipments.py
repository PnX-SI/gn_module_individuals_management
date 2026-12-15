from datetime import datetime

import pytest
from flask import url_for, g

from pypnusershub.tests.utils import set_logged_user
from geonature.tests.utils import get_id_nomenclature
from geonature.utils.env import db
from pypnusershub.db.models import User
from sqlalchemy import select

from gn_module_individuals_management.models import TrackingEquipments
from gn_module_individuals_management.schemas import (
    TrackingEquipmentDetailSchema,
    TrackingEquipmentWriteSchema,
)
from gn_module_individuals_management.utils.errors import ApiErrorCode


def _equipment_payload(**fields):
    """Equipment body with the required fields, overridden by ``fields``."""
    return {
        "id_nomenclature_equipment_type": get_id_nomenclature(
            nomenclature_type_mnemonique="TYPE_DISPO_SUIVI", cd_nomenclature="1"
        ),
        # id_referer is optional: any existing role satisfies the FK and the validator.
        "id_referer": db.session.scalar(select(User.id_role).order_by(User.id_role).limit(1)),
        **fields,
    }


# ===========================================================================
# GET /equipments  (list_equipments)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestListEquipments:

    # Test unauthenticated first (no auth token set yet for the class client)
    def test_unauthenticated_returns_401(self):
        r = self.client.get(url_for("individuals.list_equipments"))
        assert r.status_code == 401

    def test_forbidden_without_rights(self, users):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.get(url_for("individuals.list_equipments"))
        assert r.status_code == 403

    def test_without_pagination_returns_list(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments"))
        assert r.status_code == 200
        assert isinstance(r.get_json(), list)

    def test_with_pagination_returns_paginated_object(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", page=1, per_page=2))
        assert r.status_code == 200
        payload = r.get_json()
        for key in ("items", "page", "per_page", "total", "pages", "has_next", "has_prev"):
            assert key in payload, f"Clé manquante dans la réponse paginée : {key}"
        assert isinstance(payload["items"], list)

    def test_pagination_page_and_per_page(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", page=1, per_page=1))
        payload = r.get_json()
        assert len(payload["items"]) == 1
        assert payload["per_page"] == 1
        assert payload["page"] == 1

    EXPECTED_FIELDS = {
        "id_tracking_equipment",
        "provider_name",
        "equipment_code",
        "id_nomenclature_equipment_type",
        "nomenclature_equipment_type_name",
        "digitiser_name",
        "referer_name",
        "last_individual_equipped_name",
        "meta_create_date",
    }

    def test_item_contains_expected_fields(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", page=1, per_page=1))
        item = r.get_json()["items"][0]
        missing = self.EXPECTED_FIELDS - item.keys()
        assert not missing, f"Champs manquants dans l'item : {missing}"

    def test_filter_by_provider_name_no_match(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.list_equipments", provider_name="__no_match_xyz__")
        )
        assert r.get_json() == []

    def test_filter_by_id_referer_no_match(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", id_referer=-1))
        assert r.get_json() == []

    def test_filter_by_id_nomenclature_equipment_type_no_match(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.list_equipments", id_nomenclature_equipment_type=-1)
        )
        assert r.get_json() == []

    def test_filter_by_cd_nom_no_match(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", cd_nom=-1))
        assert r.get_json() == []

    def test_filter_by_search_matches_equipment_label(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", search="ornitela"))
        # The DB may hold other rows also matching "ornitela": only check that our
        # fixture equipments land on the right side of the filter.
        ids = {item["id_tracking_equipment"] for item in r.get_json()}
        assert equipments[0].id_tracking_equipment in ids  # provider_name "Ornitela"
        assert equipments[3].id_tracking_equipment in ids  # provider_name "Ornitela"
        assert equipments[1].id_tracking_equipment not in ids  # provider_name "Lotek"
        assert equipments[2].id_tracking_equipment not in ids  # provider_name "Vifly"

    def test_filter_by_search_no_match_returns_empty(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", search="__no_match_xyz__"))
        assert r.get_json() == []

    # --- available filter ---------------------------------------------

    def test_available_true_excludes_equipment_with_active_deployment(
        self, users, equipment_with_deployment, equipments
    ):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available="true"))
        ids = {item["id_tracking_equipment"] for item in r.get_json()}
        assert equipment_with_deployment.id_tracking_equipment not in ids
        # equipments without any deployment remain available.
        assert equipments[0].id_tracking_equipment in ids

    def test_available_false_returns_equipment_with_active_deployment(
        self, users, equipment_with_deployment
    ):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available="false"))
        ids = {item["id_tracking_equipment"] for item in r.get_json()}
        assert equipment_with_deployment.id_tracking_equipment in ids

    def test_available_true_includes_equipment_whose_deployment_was_removed(
        self, users, equipment_with_deployment
    ):
        # A removal_date on the last deployment makes the equipment available again.
        equipment_with_deployment.deployments[0].removal_date = datetime(2024, 6, 1)
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available="true"))
        ids = {item["id_tracking_equipment"] for item in r.get_json()}
        assert equipment_with_deployment.id_tracking_equipment in ids

    @pytest.mark.parametrize("value", ["true", "1", "yes", "y"])
    def test_available_accepts_truthy_aliases(self, users, equipments, value):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available=value))
        assert r.status_code == 200

    @pytest.mark.parametrize("value", ["false", "0", "no", "n"])
    def test_available_accepts_falsy_aliases(self, users, equipments, value):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available=value))
        assert r.status_code == 200

    def test_available_invalid_value_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available="not-a-bool"))
        assert r.status_code == 400

    def test_available_invalid_value_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", available="not-a-bool"))
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.INVALID_FILTER
        assert "description" in payload

    # --- sorting -----------------------------------------------------

    # PostgreSQL sorts with the DB collation, Python by code point: only compare names
    # whose order is the same for both
    FIXTURE_NAMES = {"Lotek", "Ornitela", "Vifly"}

    def test_sort_by_provider_name_asc(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.list_equipments", prop="provider_name", dir="asc")
        )
        names = [
            i["provider_name"] for i in r.get_json() if i["provider_name"] in self.FIXTURE_NAMES
        ]
        assert names == sorted(names)

    def test_sort_by_provider_name_desc(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.list_equipments", prop="provider_name", dir="desc")
        )
        names = [
            i["provider_name"] for i in r.get_json() if i["provider_name"] in self.FIXTURE_NAMES
        ]
        assert names == sorted(names, reverse=True)

    @pytest.mark.parametrize(
        "prop",
        [
            "nomenclature_equipment_type_name",
            "digitiser_name",
            "referer_name",
            "last_individual_equipped_name",
        ],
    )
    def test_sort_by_computed_field_does_not_error(self, users, equipments, prop):
        """Regression test: these `prop` values only exist as computed schema
        fields, not as TrackingEquipments model columns. Sorting on them used to
        raise AttributeError ('NoneType' object has no attribute 'desc')."""
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", prop=prop, dir="asc"))
        assert r.status_code == 200
        # The DB is shared with seed/migration data, so we only check that our
        # fixture equipments are present, not that they are the only ones returned.
        returned_ids = {item["id_tracking_equipment"] for item in r.get_json()}
        expected_ids = {d.id_tracking_equipment for d in equipments}
        assert expected_ids <= returned_ids

    def test_sort_unknown_prop_falls_back_without_error(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_equipments", prop="not_a_real_field"))
        assert r.status_code == 200
        returned_ids = {item["id_tracking_equipment"] for item in r.get_json()}
        expected_ids = {d.id_tracking_equipment for d in equipments}
        assert expected_ids <= returned_ids

    def test_sort_tie_breaker_is_stable_across_requests(self, users, equipments):
        """equipments[0] and equipments[3] share the same provider_name ('Ornitela'):
        the id_tracking_equipment tie-breaker must keep their relative order
        identical across repeated requests."""
        set_logged_user(self.client, users["admin_user"])
        url = url_for("individuals.list_equipments", prop="provider_name", dir="asc")
        ids_first = [item["id_tracking_equipment"] for item in self.client.get(url).get_json()]
        ids_second = [item["id_tracking_equipment"] for item in self.client.get(url).get_json()]
        assert ids_first == ids_second


# ===========================================================================
# GET /equipments/<id>  (equipment)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestGetEquipment:

    def test_unauthenticated_returns_401(self, equipment):
        r = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment.id_tracking_equipment)
        )
        assert r.status_code == 401

    def test_forbidden_without_rights(self, users, equipment):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment.id_tracking_equipment)
        )
        assert r.status_code == 403

    def test_forbidden_without_scope_permission(self, users, equipments):
        # self_user a le droit R mais scope=1 (ses données uniquement).
        # equipments[0] appartient à admin_user (digitiseur ET référent) → 403
        set_logged_user(self.client, users["self_user"])
        r = self.client.get(
            url_for(
                "individuals.equipment", id_tracking_equipment=equipments[0].id_tracking_equipment
            )
        )
        assert r.status_code == 403

    def test_forbidden_scope_returns_structured_error(self, users, equipments):
        set_logged_user(self.client, users["self_user"])
        r = self.client.get(
            url_for(
                "individuals.equipment", id_tracking_equipment=equipments[0].id_tracking_equipment
            )
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.INSUFFICIENT_PERMISSIONS
        assert "description" in payload

    def test_not_found_returns_404(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.equipment", id_tracking_equipment=-1))
        assert r.status_code == 404

    def test_not_found_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.equipment", id_tracking_equipment=-1))
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.NOT_FOUND
        assert "description" in payload

    def test_returns_200_for_existing_equipment(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment.id_tracking_equipment)
        )
        assert r.status_code == 200
        data = r.get_json()
        schema = TrackingEquipmentDetailSchema()
        expected_keys = {field.data_key or name for name, field in schema.fields.items()}
        missing = expected_keys - data.keys()
        assert not missing, f"Champs manquants dans la réponse : {missing}"

    def test_payload_id_matches(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment.id_tracking_equipment)
        )
        assert r.get_json()["id_tracking_equipment"] == equipment.id_tracking_equipment

    def test_detail_includes_deployments(self, users, equipment_with_deployment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(
            url_for(
                "individuals.equipment",
                id_tracking_equipment=equipment_with_deployment.id_tracking_equipment,
            )
        )
        assert r.status_code == 200
        data = r.get_json()
        assert isinstance(data["deployments"], list)
        assert len(data["deployments"]) > 0
        assert data["deployments"][0]["individual_name"] is not None


# ===========================================================================
# POST /equipments  (create_equipment)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestCreateEquipment:

    @property
    def VALID_PAYLOAD(self):
        return _equipment_payload(provider_name="Ornitela", equipment_code="TEST_POST_001")

    def test_unauthenticated_returns_401(self):
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        assert r.status_code == 401

    def test_forbidden_without_create_permission(self, users):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        assert r.status_code == 403

    def test_returns_201_with_valid_payload(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        assert r.status_code == 201

    def test_response_contains_id(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        payload = r.get_json()
        assert "id_tracking_equipment" in payload
        assert payload["id_tracking_equipment"] is not None

    def test_response_validates_schema(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        assert r.status_code == 201
        data = r.get_json()
        expected_keys = set(TrackingEquipmentWriteSchema().fields.keys())
        missing = expected_keys - data.keys()
        assert not missing, f"Champs manquants dans la réponse : {missing}"

    def test_digitiser_is_set_from_authenticated_user(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.create_equipment"), json=self.VALID_PAYLOAD)
        equipment_id = r.get_json()["id_tracking_equipment"]
        detail = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment_id)
        ).get_json()
        assert detail["id_digitiser"] == users["admin_user"].id_role

    def test_blank_provider_name_is_stored_as_null(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json=_equipment_payload(provider_name="   ", equipment_code="X"),
        )
        assert r.status_code == 201
        data = r.get_json()
        assert data["provider_name"] is None
        assert data["equipment_code"] == "X"

    def test_provider_name_and_referer_are_optional(self, users):
        set_logged_user(self.client, users["admin_user"])
        payload = _equipment_payload(equipment_code="NO_PROVIDER_001")
        del payload["id_referer"]
        r = self.client.post(url_for("individuals.create_equipment"), json=payload)
        assert r.status_code == 201
        created = db.session.get(TrackingEquipments, r.get_json()["id_tracking_equipment"])
        assert created.provider_name is None
        assert created.id_referer is None
        # Without provider name, the label is the equipment code alone (no leading "-").
        assert created.equipment_label == "NO_PROVIDER_001"
        assert (
            db.session.scalar(
                select(TrackingEquipments.equipment_label).where(
                    TrackingEquipments.id_tracking_equipment == created.id_tracking_equipment
                )
            )
            == "NO_PROVIDER_001"
        )

    def test_empty_code_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json=_equipment_payload(provider_name="Ornitela", equipment_code=""),
        )
        assert r.status_code == 400

    def test_invalid_nomenclature_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json={**self.VALID_PAYLOAD, "id_nomenclature_equipment_type": -999},
        )
        assert r.status_code == 400

    def test_invalid_referer_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json={**self.VALID_PAYLOAD, "id_referer": -999},
        )
        assert r.status_code == 400

    def test_wrong_field_type_returns_400(self, users):
        """id_referer must deserialize to an int: a non-numeric string fails at
        the marshmallow schema level, before any custom @validates runs."""
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json={**self.VALID_PAYLOAD, "id_referer": "not-an-integer"},
        )
        assert r.status_code == 400

    def test_wrong_field_type_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json={**self.VALID_PAYLOAD, "id_referer": "not-an-integer"},
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.VALIDATION_ERROR
        assert "description" in payload

    def test_computed_fields_in_payload_are_ignored(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json={
                **self.VALID_PAYLOAD,
                "nomenclature_equipment_type_name": "Balise GPS",
                "digitiser_name": "Test Agent",
                "referer_name": "Test Agent",
                "last_individual_equipped_name": None,
            },
        )
        assert r.status_code == 201

    def test_missing_body_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            data="",
            content_type="application/json",
        )
        assert r.status_code == 400
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.MISSING_JSON_BODY
        assert "description" in payload

    def test_validation_error_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.create_equipment"),
            json=_equipment_payload(provider_name="X", equipment_code="   "),
        )
        assert r.status_code == 400
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.VALIDATION_ERROR
        assert "description" in payload


# ===========================================================================
# PUT /equipments/<id>  (update_equipment)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestUpdateEquipment:

    def test_unauthenticated_returns_401(self, equipment):
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 401

    def test_forbidden_without_update_permission(self, users, equipment):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 403

    def test_forbidden_without_scope_permission(self, users, equipments):
        # self_user a le droit U mais scope=1 (ses données uniquement).
        # equipments[0] appartient à admin_user (digitiseur ET référent) → 403
        set_logged_user(self.client, users["self_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipments[0].id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 403

    def test_not_found_returns_404(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for("individuals.update_equipment", id_tracking_equipment=-1),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 404

    def test_not_found_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for("individuals.update_equipment", id_tracking_equipment=-1),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.NOT_FOUND
        assert "description" in payload

    def test_forbidden_scope_returns_structured_error(self, users, equipments):
        set_logged_user(self.client, users["self_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipments[0].id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 403
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.INSUFFICIENT_PERMISSIONS
        assert "description" in payload

    def test_returns_200_with_valid_payload(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="Ornitela Updated", equipment_code="UPD_001"),
        )
        assert r.status_code == 200

    def test_response_validates_schema(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        assert r.status_code == 200
        data = r.get_json()
        expected_keys = set(TrackingEquipmentWriteSchema().fields.keys())
        missing = expected_keys - data.keys()
        assert not missing, f"Champs manquants dans la réponse : {missing}"

    def test_response_reflects_updated_fields(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="NewProvider", equipment_code="UPD_002"),
        )
        data = r.get_json()
        assert data["provider_name"] == "NewProvider"
        assert data["equipment_code"] == "UPD_002"

    def test_digitiser_is_set_from_authenticated_user(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="X", equipment_code="Y"),
        )
        detail = self.client.get(
            url_for("individuals.equipment", id_tracking_equipment=equipment.id_tracking_equipment)
        ).get_json()
        assert detail["id_digitiser"] == users["admin_user"].id_role

    def test_computed_fields_in_payload_are_ignored(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(
                provider_name="X",
                equipment_code="Y",
                nomenclature_equipment_type_name="Balise GPS",
                digitiser_name="Test Agent",
            ),
        )
        assert r.status_code == 200

    def test_empty_provider_name_clears_it(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(provider_name="", equipment_code="X"),
        )
        assert r.status_code == 200
        assert r.get_json()["provider_name"] is None

    def test_invalid_nomenclature_returns_400(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json={
                "provider_name": "X",
                "equipment_code": "Y",
                "id_nomenclature_equipment_type": -999,
            },
        )
        assert r.status_code == 400

    def test_wrong_field_type_returns_400(self, users, equipment):
        """id_referer must deserialize to an int: a non-numeric string fails at
        the marshmallow schema level, before any custom @validates runs."""
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(
                provider_name="X", equipment_code="Y", id_referer="not-an-integer"
            ),
        )
        assert r.status_code == 400

    def test_wrong_field_type_returns_structured_error(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            json=_equipment_payload(
                provider_name="X", equipment_code="Y", id_referer="not-an-integer"
            ),
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.VALIDATION_ERROR
        assert "description" in payload

    def test_missing_body_returns_400(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            data="",
            content_type="application/json",
        )
        assert r.status_code == 400

    def test_missing_body_returns_structured_error(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.put(
            url_for(
                "individuals.update_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            ),
            data="",
            content_type="application/json",
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.MISSING_JSON_BODY
        assert "description" in payload


# ===========================================================================
# DELETE /equipments/<id>  (delete_equipment)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestDeleteEquipment:

    def test_unauthenticated_returns_401(self, equipment):
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            )
        )
        assert r.status_code == 401

    def test_forbidden_without_delete_permission(self, users, equipment):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            )
        )
        assert r.status_code == 403

    def test_forbidden_without_scope_permission(self, users, equipments):
        # self_user a le droit D mais scope=1 (ses données uniquement).
        # equipments[0] appartient à admin_user (digitiseur ET référent) → 403
        set_logged_user(self.client, users["self_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipments[0].id_tracking_equipment,
            )
        )
        assert r.status_code == 403

    def test_forbidden_scope_returns_structured_error(self, users, equipments):
        set_logged_user(self.client, users["self_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipments[0].id_tracking_equipment,
            )
        )
        assert r.status_code == 403
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.INSUFFICIENT_PERMISSIONS
        assert "description" in payload

    def test_not_found_returns_404(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(url_for("individuals.delete_equipment", id_tracking_equipment=-1))
        assert r.status_code == 404

    def test_returns_204_for_existing_equipment(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            )
        )
        assert r.status_code == 204

    def test_response_body_is_empty(self, users, equipment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment.id_tracking_equipment,
            )
        )
        assert r.data == b""

    def test_equipment_no_longer_exists_after_delete(self, users, equipment):
        equipment_id = equipment.id_tracking_equipment
        set_logged_user(self.client, users["admin_user"])
        self.client.delete(
            url_for("individuals.delete_equipment", id_tracking_equipment=equipment_id)
        )
        r = self.client.get(url_for("individuals.equipment", id_tracking_equipment=equipment_id))
        assert r.status_code == 404

    def test_conflict_if_equipment_has_deployments(self, users, equipment_with_deployment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment_with_deployment.id_tracking_equipment,
            )
        )
        assert r.status_code == 409

    def test_not_found_returns_structured_error(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(url_for("individuals.delete_equipment", id_tracking_equipment=-1))
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.NOT_FOUND
        assert "description" in payload

    def test_conflict_returns_structured_error(self, users, equipment_with_deployment):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.delete(
            url_for(
                "individuals.delete_equipment",
                id_tracking_equipment=equipment_with_deployment.id_tracking_equipment,
            )
        )
        payload = r.get_json()
        assert payload.get("name") == ApiErrorCode.HAS_DEPLOYMENT
        assert "description" in payload
        assert (
            payload.get("params", {}).get("id") == equipment_with_deployment.id_tracking_equipment
        )
        assert payload.get("params", {}).get("nb") == 1


# ===========================================================================
# GET /equipments/provider_names  (list_provider_names)
# ===========================================================================


@pytest.fixture
def autocomplete_equipments(users):
    names = ["Zzprov Alpha", "  Zzprov Alpha ", "Zzprov alpha", "Prefix Zzprov", "", None]
    id_type = get_id_nomenclature(
        nomenclature_type_mnemonique="TYPE_DISPO_SUIVI", cd_nomenclature="1"
    )
    with db.session.begin_nested():
        db.session.add_all(
            [
                TrackingEquipments(
                    provider_name=name,
                    equipment_code=f"zzcode{i}",
                    id_nomenclature_equipment_type=id_type,
                    id_digitiser=users["admin_user"].id_role,
                    id_referer=users["admin_user"].id_role,
                )
                for i, name in enumerate(names)
            ]
        )
        db.session.flush()


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestListProviderNames:

    def test_unauthenticated_returns_401(self):
        r = self.client.get(url_for("individuals.list_provider_names"))
        assert r.status_code == 401

    def test_forbidden_without_rights(self, users):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.get(url_for("individuals.list_provider_names"))
        assert r.status_code == 403

    def test_returns_distinct_trimmed_values(self, users, autocomplete_equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_provider_names", search="zzprov"))
        assert r.status_code == 200
        values = r.get_json()
        # Case variants are kept so that the user sees them
        assert sorted(values) == sorted(["Zzprov Alpha", "Zzprov alpha", "Prefix Zzprov"])
        # Prefix matches come first
        assert values[-1] == "Prefix Zzprov"

    def test_empty_values_are_excluded(self, users, autocomplete_equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_provider_names", limit=100))
        assert "" not in r.get_json()
        assert None not in r.get_json()

    def test_limit(self, users, autocomplete_equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_provider_names", search="zzprov", limit=1))
        assert len(r.get_json()) == 1

    def test_invalid_limit_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.get(url_for("individuals.list_provider_names", limit=0))
        assert r.status_code == 400
        assert r.get_json().get("name") == ApiErrorCode.INVALID_FILTER
