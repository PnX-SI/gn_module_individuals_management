import csv
import io

import pytest
from flask import url_for

from pypnusershub.tests.utils import set_logged_user

from gn_module_individuals_management.blueprint import blueprint

# Fixture of synthese observations linked to individuals, shared with the list tests
from .test_routes_observations import observations  # noqa: F401


def _csv_rows(response):
    return list(csv.DictReader(io.StringIO(response.get_data(as_text=True)), delimiter=";"))


def _csv_header(response):
    return response.get_data(as_text=True).splitlines()[0].replace('"', "").split(";")


# ===========================================================================
# POST /individuals/export/<export_format>  (export_individuals)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestExportIndividuals:
    def test_unauthenticated_returns_401(self):
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        assert r.status_code == 401

    def test_forbidden_without_rights(self, users):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        assert r.status_code == 403

    def test_unsupported_format_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="shapefile"))
        assert r.status_code == 400

    def test_csv_returns_attachment(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]

    def test_csv_contains_expected_rows(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True)), delimiter=";"))
        names = {row["individual_name"] for row in rows}
        assert {i.individual_name for i in individuals} <= names

    def test_csv_respects_active_filter(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.export_individuals", export_format="csv", active="false")
        )
        rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True)), delimiter=";"))
        names = {row["individual_name"] for row in rows}
        assert "Individu Inactif Admin" in names
        assert "Individu Actif Admin" not in names

    def test_csv_respects_scope(self, users, individuals):
        # self_user has E/R with scope=1 (own data only): only the individual
        # digitised by self_user must be exported.
        set_logged_user(self.client, users["self_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True)), delimiter=";"))
        names = {row["individual_name"] for row in rows}
        assert "Individu Actif Self" in names
        assert "Individu Actif Admin" not in names

    def test_geojson_returns_feature_collection(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="geojson"))
        assert r.status_code == 200
        payload = r.get_json()
        assert payload["type"] == "FeatureCollection"
        ids = {feature["properties"]["id_individual"] for feature in payload["features"]}
        assert {i.id_individual for i in individuals} <= ids

    def test_gpkg_returns_attachment(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="gpkg"))
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]
        assert r.data  # non-empty binary content


# ===========================================================================
# POST /equipments/export/<export_format>  (export_equipments)
# ===========================================================================


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestExportEquipments:
    def test_unauthenticated_returns_401(self):
        r = self.client.post(url_for("individuals.export_equipments", export_format="csv"))
        assert r.status_code == 401

    def test_forbidden_without_rights(self, users):
        set_logged_user(self.client, users["noright_user"])
        r = self.client.post(url_for("individuals.export_equipments", export_format="csv"))
        assert r.status_code == 403

    def test_unsupported_format_returns_400(self, users):
        # geojson/gpkg are not allowed
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_equipments", export_format="geojson"))
        assert r.status_code == 400

    def test_csv_returns_attachment(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_equipments", export_format="csv"))
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]

    def test_csv_contains_expected_rows(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_equipments", export_format="csv"))
        rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True)), delimiter=";"))
        provider_ids = {row["equipment_code"] for row in rows}
        assert {d.equipment_code for d in equipments} <= provider_ids

    def test_csv_respects_provider_name_filter(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(
            url_for("individuals.export_equipments", export_format="csv", provider_name="Lotek")
        )
        rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True)), delimiter=";"))
        provider_names = {row["provider_name"] for row in rows}
        assert provider_names <= {"Lotek"}
        assert "Balise 57" in {row["equipment_code"] for row in rows}

    def test_csv_columns_follow_export_columns_order(self, users, equipments):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_equipments", export_format="csv"))
        assert _csv_header(r) == blueprint.config["EQUIPMENTS"]["EXPORT_COLUMNS"]


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestExportIndividualsColumns:
    def test_csv_columns_follow_export_columns_order(self, users, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self.client.post(url_for("individuals.export_individuals", export_format="csv"))
        assert _csv_header(r) == blueprint.config["INDIVIDUALS"]["EXPORT_COLUMNS"]


# ===========================================================================
# POST /observations/export/<export_format>  (export_observations)
# ===========================================================================


def _fixture_rows(rows, observations):
    """Exported rows that belong to the observations fixture (the test database
    may contain other synthese data), in the exported order."""
    fixture_ids = {str(o.id_synthese) for o in observations.values()}
    return [row for row in rows if row["id_synthese"] in fixture_ids]


@pytest.mark.usefixtures("client_class", "temporary_transaction")
class TestExportObservations:
    def _export(self, export_format="csv", **params):
        return self.client.post(
            url_for("individuals.export_observations", export_format=export_format, **params)
        )

    def test_unauthenticated_returns_401(self):
        assert self._export().status_code == 401

    def test_no_synthese_permission_returns_403(self, users):
        set_logged_user(self.client, users["noright_user"])
        assert self._export().status_code == 403

    def test_blurring_permission_returns_403(self, users):
        set_logged_user(self.client, users["user_with_blurring"])
        assert self._export().status_code == 403

    def test_unsupported_format_returns_400(self, users):
        set_logged_user(self.client, users["admin_user"])
        assert self._export("shapefile").status_code == 400

    def test_csv_returns_attachment_with_export_columns(self, users, observations):
        set_logged_user(self.client, users["admin_user"])
        r = self._export()
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]
        assert _csv_header(r) == blueprint.config["OBSERVATIONS"]["EXPORT_COLUMNS"]

    def test_csv_only_observations_with_individual(self, users, observations, individuals):
        set_logged_user(self.client, users["admin_user"])
        rows = _fixture_rows(_csv_rows(self._export()), observations)
        assert {int(row["id_synthese"]) for row in rows} == {
            observations["ind0_old"].id_synthese,
            observations["ind0_recent"].id_synthese,
            observations["ind2"].id_synthese,
        }
        names = {row["individual_name"] for row in rows}
        assert names == {individuals[0].individual_name, individuals[2].individual_name}

    def test_csv_respects_filters(self, users, observations, individuals):
        set_logged_user(self.client, users["admin_user"])
        r = self._export(id_individual=individuals[0].id_individual)
        rows = _fixture_rows(_csv_rows(r), observations)
        assert {int(row["id_synthese"]) for row in rows} == {
            observations["ind0_old"].id_synthese,
            observations["ind0_recent"].id_synthese,
        }

    def test_csv_respects_sort(self, users, observations):
        set_logged_user(self.client, users["admin_user"])
        ascending = _fixture_rows(
            _csv_rows(self._export(prop="date_min", dir="asc")), observations
        )
        assert [int(row["id_synthese"]) for row in ascending] == [
            observations["ind0_old"].id_synthese,
            observations["ind2"].id_synthese,
            observations["ind0_recent"].id_synthese,
        ]

    def test_geojson_returns_feature_collection(self, users, observations):
        set_logged_user(self.client, users["admin_user"])
        r = self._export("geojson", id_individual=observations["ind2"].id_individual)
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]
        payload = r.get_json()
        assert payload["type"] == "FeatureCollection"
        feature = next(
            f for f in payload["features"] if f["id"] == observations["ind2"].id_synthese
        )
        assert feature["geometry"]["type"] == "Point"
        assert feature["properties"]["individual_name"] is not None

    def test_gpkg_returns_attachment(self, users, observations):
        set_logged_user(self.client, users["admin_user"])
        r = self._export("gpkg")
        assert r.status_code == 200
        assert "attachment" in r.headers["Content-Disposition"]
        assert r.headers["Content-Disposition"].endswith(".gpkg")
