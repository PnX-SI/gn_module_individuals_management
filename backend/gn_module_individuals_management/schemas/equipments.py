from geonature.utils.env import db, ma
from marshmallow import fields, pre_load, validates, validates_schema, ValidationError
from utils_flask_sqla.schema import SmartRelationshipsMixin

from geonature.utils.schema import CruvedSchemaMixin
from pypnnomenclature.utils import NomenclaturesConverter
from pypnnomenclature.models import TNomenclatures
from pypnnomenclature.schemas import NomenclatureSchema
from pypnusershub.schemas import UserSafeSchema
from pypnusershub.db.models import User
from geonature.core.gn_monitoring.models import TIndividuals

from .. import MODULE_CODE
from ..models import TrackingEquipments, IndividualDeployments
from .deployments import DeploymentSummarySchema
from .utils import get_label, is_nomenclature_of_type
from ..utils.errors import APIError, ApiErrorCode


class TrackingEquipmentBaseSchema(
    CruvedSchemaMixin, SmartRelationshipsMixin, ma.SQLAlchemyAutoSchema
):
    """Raw columns plus computed labels. No relationships exposed: see
    TrackingEquipmentDetailSchema for the full nested objects."""

    class Meta:
        model = TrackingEquipments
        include_fk = True
        load_instance = True
        sqla_session = db.session
        include_relationships = False
        model_converter = NomenclaturesConverter
        feature_id = "id_tracking_equipment"

    __module_code__ = MODULE_CODE
    __object_code__ = "INDIVIDUALS"

    id_tracking_equipment = ma.auto_field(dump_only=True)
    meta_create_date = fields.Date(format="%Y-%m-%d", dump_only=True)
    meta_update_date = fields.Date(format="%Y-%m-%d", dump_only=True)
    comment = ma.auto_field()
    # id_digitiser is always set by the route from the current user, regardless of
    # what is submitted here (see routes/equipments.py), so it must not be loadable.
    id_digitiser = fields.Integer(dump_only=True)

    nomenclature_equipment_type_name = fields.Method("get_nomenclature_name", dump_only=True)
    digitiser_name = fields.Method("get_digitiser_name", dump_only=True)
    referer_name = fields.Method("get_referer_name", dump_only=True)
    equipment_label = fields.Method("get_equipment_label", dump_only=True)

    # Validators

    @pre_load
    def blank_provider_name_to_none(self, data, **kwargs):
        """provider_name is optional: an empty or blank value is stored as NULL."""
        provider_name = data.get("provider_name")
        if isinstance(provider_name, str) and not provider_name.strip():
            data = {**data, "provider_name": None}
        return data

    @validates("equipment_code")
    def validate_equipment_code(self, value, **kwargs):
        if not value or not value.strip():
            raise APIError(
                ApiErrorCode.VALIDATION_ERROR,
                "The equipment code can't be empty",
                400,
            )
        return value

    @validates("id_nomenclature_equipment_type")
    def validate_nomenclature_equipment_type(self, value, **kwargs):
        if value is None:
            return value
        nomenclature = db.session.execute(
            db.select(TNomenclatures).filter_by(id_nomenclature=value)
        ).scalar_one_or_none()
        if nomenclature is None:
            raise APIError(
                ApiErrorCode.VALIDATION_ERROR,
                f"The #{value} nomenclature is not found in configured nomenclatures",
                400,
            )
        if not is_nomenclature_of_type(nomenclature, "TYPE_DISPO_SUIVI"):
            raise APIError(
                ApiErrorCode.VALIDATION_ERROR,
                f"The #{value} nomenclature is not of the expected type (TYPE_DISPO_SUIVI)",
                400,
            )
        return value

    @validates("id_referer")
    def validate_referer(self, value, **kwargs):
        if value is None:
            return value
        user = db.session.execute(db.select(User).filter_by(id_role=value)).scalar_one_or_none()
        if user is None:
            raise APIError(
                ApiErrorCode.VALIDATION_ERROR,
                f"The #{value} referer (user) do not exist.",
                400,
            )
        return value

    # Serialization

    def get_nomenclature_name(self, obj):
        if obj.nomenclature_equipment_type:
            return get_label(obj.nomenclature_equipment_type)
        return None

    def get_digitiser_name(self, obj):
        if obj.digitiser:
            return f"{obj.digitiser.prenom_role} {obj.digitiser.nom_role}"
        return None

    def get_referer_name(self, obj):
        if obj.referer:
            return f"{obj.referer.prenom_role} {obj.referer.nom_role}"
        return None

    def get_equipment_label(self, obj):
        return obj.equipment_label


class TrackingEquipmentListSchema(TrackingEquipmentBaseSchema):
    """Adds only computed fields on top of the base: no relationships."""

    __module_code__ = MODULE_CODE
    __object_code__ = "INDIVIDUALS"

    last_individual_equipped_name = fields.Method(
        "get_last_individual_equipped_name", dump_only=True
    )

    def get_last_individual_equipped_name(self, obj):
        if not obj.deployments:
            return None
        last_deployment = obj.deployments[0]
        if last_deployment.individual:
            individual = last_deployment.individual
            name = individual.individual_name
            if individual.taxon and individual.taxon.nom_vern:
                return f"{name} ({individual.taxon.nom_vern})"
            return name
        return None


class TrackingEquipmentDetailSchema(TrackingEquipmentBaseSchema):
    """All of the model's relationships, in addition to the base fields."""

    __module_code__ = MODULE_CODE
    __object_code__ = "INDIVIDUALS"

    nomenclature_equipment_type = fields.Nested(NomenclatureSchema, dump_only=True)
    referer = fields.Nested(UserSafeSchema, dump_only=True)
    digitiser = fields.Nested(UserSafeSchema, dump_only=True)
    # Named differently from the model's `deployments` relationship: SmartRelationshipsMixin
    # would otherwise try to read `.deferred` off that RelationshipProperty and crash, since
    # only ColumnProperty supports it. data_key keeps the JSON output key as "deployments".
    deployments_list = fields.Method("get_deployments", dump_only=True, data_key="deployments")

    def get_deployments(self, obj):
        if not obj.deployments:
            return []
        return DeploymentSummarySchema(many=True).dump(obj.deployments)


class TrackingEquipmentWriteSchema(TrackingEquipmentBaseSchema):
    class Meta(TrackingEquipmentBaseSchema.Meta):
        exclude = (
            "nomenclature_equipment_type_name",
            "referer_name",
            "digitiser_name",
            "equipment_label",
        )
