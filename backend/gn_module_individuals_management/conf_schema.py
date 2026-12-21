"""
Toml Schema Specification for Configuration Parameters
"""

from marshmallow import Schema, fields


class AdditionalFieldSchema(Schema):
    CD_NOM = fields.Integer(required=True)
    DATASET_SHORT_NAME = fields.String(required=True)
    ID_DATASET = fields.Integer(required=True)


class GlobalSchema(Schema):
    ID_TAXON_LIST = fields.Integer(load_default=None)
    SELECTED_LAYER_COLOR = fields.String(load_default="#d7191c")
    UNSELECTED_LAYER_COLOR = fields.String(load_default="#007bff")


class IndividualsSchema(Schema):
    DEFAULT_PAGE_SIZE = fields.Integer(load_default=10)
    LIST_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "individual_name",
            "taxref_nom_vern",
            "nomenclature_sex_name",
            "last_observation_date",
            "active",
        ],
    )
    TAXON_DATASET = fields.List(fields.Nested(AdditionalFieldSchema), load_default=list)
    MAX_OBS_NB = fields.Integer(load_default=20)
    FIRST_LAYER_COLOR = fields.String(load_default="#fa9a00")
    NB_MAX_EXPORT = fields.Integer(load_default=50000)
    EXPORT_FORMAT = fields.List(fields.String(), load_default=["csv", "geojson", "gpkg"])
    EXPORT_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "id_individual",
            "individual_name",
            "taxref_cd_nom",
            "taxref_nom_vern",
            "nomenclature_sex_name",
            "active",
            "digitiser_name",
            "last_observation_date",
            "last_observation_observers_name",
        ],
    )


class ObservationsSchema(Schema):
    DEFAULT_PAGE_SIZE = fields.Integer(load_default=10)
    LIST_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "individual_name",
            "nom_vern_or_lb_nom",
            "date_min",
            "observers",
            "dataset_name",
        ],
    )
    NB_MAX_OBS = fields.Integer(load_default=50000)
    NB_MAX_EXPORT = fields.Integer(load_default=50000)
    EXPORT_FORMAT = fields.List(fields.String(), load_default=["csv", "geojson", "gpkg"])
    # VSyntheseForWebApp columns, plus the computed individual_name and
    # nom_vern_or_lb_nom. id_individual and individual_name are always added.
    EXPORT_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "id_synthese",
            "id_individual",
            "individual_name",
            "cd_nom",
            "nom_vern_or_lb_nom",
            "date_min",
            "date_max",
            "observers",
            "count_min",
            "count_max",
            "dataset_name",
            "comment_description",
        ],
    )


class EquipmentsSchema(Schema):
    DEFAULT_PAGE_SIZE = fields.Integer(load_default=10)
    LIST_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "provider_name",
            "equipment_code",
            "nomenclature_equipment_type_name",
            "referer_name",
            "last_individual_equipped_name",
            "meta_create_date",
        ],
    )
    NB_MAX_EXPORT = fields.Integer(load_default=50000)
    EXPORT_FORMAT = fields.List(fields.String(), load_default=["csv"])
    EXPORT_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "id_tracking_equipment",
            "provider_name",
            "equipment_code",
            "nomenclature_equipment_type_name",
            "referer_name",
            "last_individual_equipped_name",
            "digitiser_name",
            "meta_create_date",
        ],
    )


class DeploymentsSchema(Schema):
    LIST_COLUMNS = fields.List(
        fields.String(),
        load_default=[
            "deployment_type_name",
            "deployment_location_name",
            "tracking_equipment_info",
            "install_date",
            "removal_date",
        ],
    )


class GnModuleSchemaConf(Schema):
    GLOBAL = fields.Nested(GlobalSchema, load_default=GlobalSchema().load({}))
    INDIVIDUALS = fields.Nested(IndividualsSchema, load_default=IndividualsSchema().load({}))
    EQUIPMENTS = fields.Nested(EquipmentsSchema, load_default=EquipmentsSchema().load({}))
    DEPLOYMENTS = fields.Nested(DeploymentsSchema, load_default=DeploymentsSchema().load({}))
    OBSERVATIONS = fields.Nested(ObservationsSchema, load_default=ObservationsSchema().load({}))
