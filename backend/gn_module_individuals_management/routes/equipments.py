import json

from flask import request, jsonify, g, make_response
from marshmallow import EXCLUDE, ValidationError

from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.exc import IntegrityError

from geonature.core.gn_permissions import decorators as permissions
from geonature.core.gn_permissions.decorators import login_required
from geonature.core.gn_monitoring.models import TIndividuals
from geonature.utils.env import db
from utils_flask_sqla.response import json_resp, to_csv_resp

from pypnnomenclature.models import TNomenclatures
from pypnnomenclature.schemas import NomenclatureSchema
from pypnusershub.db.models import User
from ..utils.errors import APIError, ApiErrorCode

from .. import MODULE_CODE
from ..schemas import (
    TrackingEquipmentDetailSchema,
    TrackingEquipmentListSchema,
    TrackingEquipmentWriteSchema,
)
from ..models import TrackingEquipments, IndividualDeployments

from ..blueprint import blueprint
from .utils import (
    check_export_format,
    distinct_values,
    export_filename,
    parse_bool,
    parse_sort,
)


def _equipment_available_expression():
    """A equipment is available when it has 0 deployment, or when its last
    deployment has a  removal_date."""
    has_deployment = (
        db.select(IndividualDeployments.id_deployment)
        .where(
            IndividualDeployments.id_tracking_equipment == TrackingEquipments.id_tracking_equipment
        )
        .correlate(TrackingEquipments)
        .exists()
    )
    last_removal_date = (
        db.select(IndividualDeployments.removal_date)
        .where(
            IndividualDeployments.id_tracking_equipment == TrackingEquipments.id_tracking_equipment
        )
        .order_by(IndividualDeployments.install_date.desc())
        .limit(1)
        .correlate(TrackingEquipments)
        .scalar_subquery()
    )
    return db.or_(~has_deployment, last_removal_date.isnot(None))


def _parse_equipment_filters(args):
    return {
        "cd_nom": args.get("cd_nom", type=int),
        "equipment_type": args.get("id_nomenclature_equipment_type", type=int),
        "provider_name": args.get("provider_name", type=str),
        "search": args.get("search", type=str),
        "id_referer": args.get("id_referer", type=int),
        "available": parse_bool(args.get("available"), "available"),
    }


_EQUIPMENT_VIRTUAL_SORT_COLS = {
    "referer_name": (
        db.select(func.concat(User.prenom_role, " ", User.nom_role))
        .where(User.id_role == TrackingEquipments.id_referer)
        .correlate(TrackingEquipments)
        .scalar_subquery()
    ),
    "nomenclature_equipment_type_name": (
        db.select(TNomenclatures.label_default)
        .where(TNomenclatures.id_nomenclature == TrackingEquipments.id_nomenclature_equipment_type)
        .correlate(TrackingEquipments)
        .scalar_subquery()
    ),
    "last_individual_equipped_name": (
        db.select(TIndividuals.individual_name)
        .join(
            IndividualDeployments,
            IndividualDeployments.id_individual == TIndividuals.id_individual,
        )
        .where(
            IndividualDeployments.id_tracking_equipment == TrackingEquipments.id_tracking_equipment
        )
        .order_by(IndividualDeployments.install_date.desc())
        .limit(1)
        .correlate(TrackingEquipments)
        .scalar_subquery()
    ),
}


def _apply_filters(query, filters):
    if filters["equipment_type"] is not None:
        query = query.where(
            TrackingEquipments.id_nomenclature_equipment_type == filters["equipment_type"]
        )
    if filters["provider_name"]:
        query = query.where(
            TrackingEquipments.provider_name.ilike(f"%{filters['provider_name']}%")
        )
    if filters["search"]:
        query = query.where(TrackingEquipments.equipment_label.ilike(f"%{filters['search']}%"))
    if filters["id_referer"] is not None:
        query = query.where(TrackingEquipments.id_referer == filters["id_referer"])
    if filters["available"] is not None:
        available_expr = _equipment_available_expression()
        query = query.where(available_expr if filters["available"] else ~available_expr)
    if filters["cd_nom"] is not None:
        query = query.where(
            db.select(IndividualDeployments.id_deployment)
            .join(TIndividuals, TIndividuals.id_individual == IndividualDeployments.id_individual)
            .where(
                IndividualDeployments.id_tracking_equipment
                == TrackingEquipments.id_tracking_equipment,
                TIndividuals.cd_nom == filters["cd_nom"],
            )
            .exists()
        )
    return query


def _build_equipments_query(
    scope, filters, *, prop="meta_create_date", dir="desc", eager_load=True
):
    sort_col = _EQUIPMENT_VIRTUAL_SORT_COLS.get(prop)
    if sort_col is None:
        sort_col = getattr(TrackingEquipments, prop, None)
    if sort_col is None:
        sort_col = TrackingEquipments.meta_create_date

    query = db.select(TrackingEquipments)
    if eager_load:
        query = query.options(
            joinedload(TrackingEquipments.nomenclature_equipment_type),
            selectinload(TrackingEquipments.digitiser),
            selectinload(TrackingEquipments.referer),
            joinedload(TrackingEquipments.deployments).joinedload(
                IndividualDeployments.individual
            ),
        )

    query = _apply_filters(query, filters)

    # Requested sort, then id_tracking_equipment desc as a mandatory tie-breaker
    # (same convention as occtax.repositories) for stable pagination when
    # the sort column has ties.
    query = query.order_by(
        sort_col.desc() if dir == "desc" else sort_col.asc(),
        TrackingEquipments.id_tracking_equipment.desc(),
    )

    return TrackingEquipments.filter_by_scope(query, scope)


@blueprint.route("/equipments/<int(signed=True):id_tracking_equipment>", methods=["GET"])
@login_required
@permissions.check_cruved_scope(
    "R", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
@json_resp
def equipment(id_tracking_equipment, scope):
    """
    Return one tracking equipment

    .. :quickref: Equipments;

    :param id_tracking_equipment: the id_tracking_equipment
    :type id_tracking_equipment: int

    :returns: a dict representing one tracking equipment with its nomenclatures,
        referer, digitiser and deployments
    :rtype: dict<TrackingEquipments>
    """
    # Detail schema always exposes every relationship of the model.
    relationship_fields = list(TrackingEquipments.__nomenclatures__) + ["referer", "digitiser"]
    schema = TrackingEquipmentDetailSchema(only=["+cruved"] + relationship_fields)

    query = (
        db.select(TrackingEquipments)
        .options(
            joinedload(TrackingEquipments.nomenclature_equipment_type),
            selectinload(TrackingEquipments.digitiser),
            selectinload(TrackingEquipments.referer),
            joinedload(TrackingEquipments.deployments).joinedload(
                IndividualDeployments.individual
            ),
        )
        .where(TrackingEquipments.id_tracking_equipment == id_tracking_equipment)
    )

    equipment = db.session.execute(query).unique().scalar_one_or_none()

    if equipment is None:
        raise APIError(
            ApiErrorCode.NOT_FOUND,
            f"Tracking equipment with id {id_tracking_equipment} was not found.",
            404,
        )
    if not equipment.has_instance_permission(scope):
        raise APIError(
            ApiErrorCode.INSUFFICIENT_PERMISSIONS,
            f"You do not have permission to read this equipment.",
            403,
        )
    return schema.dump(equipment)


@blueprint.route("/equipments", methods=["GET"])
@login_required
@permissions.check_cruved_scope(
    "R", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
@json_resp
def list_equipments(scope):
    """
    List tracking equipments

    .. :quickref: Equipments;

    :query int cd_nom: filter on the cd_nom of the last individual equipped
        with the equipment
    :query int id_nomenclature_equipment_type: filter on the equipment type
    :query string provider_name: filter on the provider name (partial match)
    :query string search: filter on the equipment label (``provider_name-
       equipment_code``), partial match, for autocomplete
    :query int id_referer: filter on the referer role
    :query boolean available: filter on equipment availability
    :query int page: page number, requires per_page to enable pagination
    :query int per_page: page size, requires page to enable pagination
    :query string prop: column to sort on (default: meta_create_date)
    :query string dir: sort direction, ``asc`` or ``desc`` (default: desc)

    :returns: `list<TrackingEquipments>`, wrapped in a pagination envelope
        (``items``, ``total``, ``pages``, ``has_next``...) when page and
        per_page are provided
    :rtype: dict|list
    """
    filters = _parse_equipment_filters(request.args)

    page = request.args.get("page", type=int)
    per_page = request.args.get("per_page", type=int)

    sort = parse_sort(request.args, "meta_create_date")

    paginated = page is not None and per_page is not None

    schema = TrackingEquipmentListSchema(only=["+cruved"])

    query = _build_equipments_query(scope, filters, prop=sort["prop"], dir=sort["dir"])

    if paginated:
        pagination = db.paginate(query, page=page, per_page=per_page, error_out=False)
        return {
            "items": schema.dump(pagination.items, many=True),
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "prev_num": pagination.prev_num,
            "next_num": pagination.next_num,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        }
    else:
        items = db.session.execute(query).unique().scalars().all()
        return schema.dump(items, many=True)


@blueprint.route("/equipments/provider_names", methods=["GET"])
@login_required
@permissions.check_cruved_scope(
    "R", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
@json_resp
def list_provider_names(scope):
    """
    List the distinct provider names already used, for autocomplete

    .. :quickref: Equipments;

    Not restricted by scope: the goal is to reuse existing spellings.

    :query string search: filter on the provider name (partial match)
    :query int limit: max number of values (default 20, max 100)

    :returns: `list<string>`
    :rtype: list
    """
    return distinct_values(TrackingEquipments.provider_name, request.args)


@blueprint.route("/equipments", methods=["POST"])
@login_required
@permissions.check_cruved_scope(
    "C", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
@json_resp
def create_equipment(scope):
    """
    Post one new tracking equipment

    .. :quickref: Equipments;

    Expects a JSON body matching ``TrackingEquipmentWriteSchema``.

    :returns: the created equipment
    :rtype: dict<TrackingEquipments>
    """
    data = request.get_json(silent=True)

    if not data:
        raise APIError(
            ApiErrorCode.MISSING_JSON_BODY,
            "Missing JSON request body.",
            400,
        )

    schema = TrackingEquipmentWriteSchema(unknown=EXCLUDE)
    try:
        equipment = schema.load(data)
    except ValidationError as e:
        raise APIError(
            ApiErrorCode.VALIDATION_ERROR,
            f"Validation failed: {json.dumps(e.messages)}",
            400,
        )

    equipment.id_digitiser = g.current_user.id_role

    db.session.add(equipment)
    db.session.commit()

    return schema.dump(equipment), 201


@blueprint.route("/equipments/<int(signed=True):id_tracking_equipment>", methods=["PUT"])
@login_required
@permissions.check_cruved_scope(
    "U", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
@json_resp
def update_equipment(id_tracking_equipment, scope):
    """
    Update one tracking equipment

    .. :quickref: Equipments;

    Expects a JSON body matching ``TrackingEquipmentWriteSchema``.

    :param id_tracking_equipment: the id_tracking_equipment
    :type id_tracking_equipment: int

    :returns: the updated equipment
    :rtype: dict<TrackingEquipments>
    """
    equipment = db.session.get(TrackingEquipments, id_tracking_equipment)
    if equipment is None:
        raise APIError(
            ApiErrorCode.NOT_FOUND,
            f"Tracking equipment with id {id_tracking_equipment} was not found.",
            404,
        )
    data = request.get_json(silent=True)

    if not data:
        raise APIError(
            ApiErrorCode.MISSING_JSON_BODY,
            "Missing JSON request body.",
            400,
        )
    if not equipment.has_instance_permission(scope):
        raise APIError(
            ApiErrorCode.INSUFFICIENT_PERMISSIONS,
            f"You do not have permission to update equipment {id_tracking_equipment}.",
            403,
        )

    schema = TrackingEquipmentWriteSchema(unknown=EXCLUDE)
    try:
        equipment = schema.load(data, instance=equipment)
    except ValidationError as e:
        raise APIError(
            ApiErrorCode.VALIDATION_ERROR,
            f"Validation failed: {json.dumps(e.messages)}",
            400,
        )

    equipment.id_digitiser = g.current_user.id_role

    db.session.commit()

    return schema.dump(equipment), 200


@blueprint.route("/equipments/<int(signed=True):id_tracking_equipment>", methods=["DELETE"])
@login_required
@permissions.check_cruved_scope(
    "D", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
def delete_equipment(id_tracking_equipment, scope):
    """
    Delete one tracking equipment

    .. :quickref: Equipments;

    :param id_tracking_equipment: the id_tracking_equipment
    :type id_tracking_equipment: int

    :returns: empty response
    """
    equipment = db.session.get(TrackingEquipments, id_tracking_equipment)
    if equipment is None:
        raise APIError(
            ApiErrorCode.NOT_FOUND,
            f"Tracking equipment with id {id_tracking_equipment} was not found.",
            404,
        )

    if not equipment.has_instance_permission(scope):
        raise APIError(
            ApiErrorCode.INSUFFICIENT_PERMISSIONS,
            f"You do not have permission to delete equipment {id_tracking_equipment}.",
            403,
        )

    deployment_count = db.session.scalar(
        db.select(func.count())
        .select_from(IndividualDeployments)
        .where(IndividualDeployments.id_tracking_equipment == id_tracking_equipment)
    )
    if deployment_count:
        raise APIError(
            ApiErrorCode.HAS_DEPLOYMENT,
            "This equipment cannot be deleted because it is associated with deployments.",
            409,
            params={"id": id_tracking_equipment, "nb": deployment_count},
        )

    db.session.delete(equipment)
    db.session.commit()
    return make_response("", 204)


@blueprint.route("/equipments/export/<export_format>", methods=["POST"])
@login_required
# See export_individuals() in routes/individuals.py: "R" until "E"
# is configured.
@permissions.check_cruved_scope(
    "R", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
)
# @permissions.check_cruved_scope(
#     "E", get_scope=True, module_code=MODULE_CODE, object_code="INDIVIDUALS"
# )
def export_equipments(export_format, scope):
    """
    Export the currently filtered equipments list

    .. :quickref: Equipments;

    The route is in POST to accept the same filters as GET /equipments without
    an overly long query string. Exports the whole filtered/sorted/scoped
    list (not a selection of checked rows), bounded by EQUIPMENTS.NB_MAX_EXPORT.

    :param export_format: ``csv``
    :type export_format: str

    :returns: a file attachment
    """
    entity_config = blueprint.config["EQUIPMENTS"]
    check_export_format(export_format, ["csv"])

    filters = _parse_equipment_filters(request.args)
    # eager_load=True (the default): TrackingEquipmentListSchema reads the same
    # nomenclature_equipment_type/digitiser/referer/deployments relationships as
    # list_equipments().
    query = _build_equipments_query(scope, filters).limit(entity_config["NB_MAX_EXPORT"])

    equipments = db.session.scalars(query).unique().all()

    columns = entity_config["EXPORT_COLUMNS"] or None
    schema = TrackingEquipmentListSchema(only=columns)
    return to_csv_resp(
        export_filename("equipments"),
        schema.dump(equipments, many=True),
        # Keep the configured EXPORT_COLUMNS order: dump_fields follows the
        # schema declaration order instead.
        columns=columns or list(schema.dump_fields.keys()),
        separator=";",
    )
