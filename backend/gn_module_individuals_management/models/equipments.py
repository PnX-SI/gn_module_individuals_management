from flask import g
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy import false, func, or_

from geonature.utils.env import DB
from geonature.core.gn_monitoring.models import TIndividuals
from pypnusershub.db.models import User
from pypnnomenclature.models import TNomenclatures
from pypnnomenclature.utils import NomenclaturesMixin


class TrackingEquipments(NomenclaturesMixin, DB.Model):
    __tablename__ = "t_tracking_equipments"
    __table_args__ = {"schema": "gn_individual"}

    id_tracking_equipment = DB.Column(
        DB.Integer,
        primary_key=True,
        autoincrement=True,
    )

    id_nomenclature_equipment_type = DB.Column(
        "id_nomenclature_equipment_type",
        DB.Integer,
        DB.ForeignKey(TNomenclatures.id_nomenclature),
        nullable=False,
    )

    provider_name = DB.Column(
        "provider_name",
        DB.String(50),
        nullable=True,
    )

    equipment_code = DB.Column(
        "equipment_code",
        DB.String(50),
        nullable=False,
    )

    id_referer = DB.Column(
        "id_referer",
        DB.Integer,
        DB.ForeignKey("utilisateurs.t_roles.id_role"),
        nullable=True,
    )

    comment = DB.Column(
        "comment",
        DB.Text,
        nullable=True,
    )

    id_digitiser = DB.Column(
        "id_digitiser",
        DB.Integer,
        DB.ForeignKey("utilisateurs.t_roles.id_role"),
        nullable=False,
    )

    meta_create_date = DB.Column(
        "meta_create_date",
        DB.Date,
        nullable=False,
    )

    meta_update_date = DB.Column(
        "meta_update_date",
        DB.Date,
        nullable=True,
    )

    # Relationships
    nomenclature_equipment_type = DB.relationship(
        TNomenclatures,
        foreign_keys=[id_nomenclature_equipment_type],
    )

    referer = DB.relationship(
        User,
        primaryjoin=(User.id_role == id_referer),
        foreign_keys=[id_referer],
        lazy="select",
    )

    digitiser = DB.relationship(
        User,
        primaryjoin=(User.id_role == id_digitiser),
        foreign_keys=[id_digitiser],
        lazy="select",
    )

    deployments = DB.relationship(
        "IndividualDeployments",
        primaryjoin="TrackingEquipments.id_tracking_equipment == IndividualDeployments.id_tracking_equipment",
        foreign_keys="IndividualDeployments.id_tracking_equipment",
        lazy="select",
        order_by="IndividualDeployments.install_date.desc()",
        back_populates="tracking_equipment",
    )

    @hybrid_property
    def equipment_label(self):
        """Human-readable equipment identifier, e.g. ``Ornitela-XY123``, or just
        the equipment code when there is no provider name.

        Single source of truth for both the equipments list/detail display and
        the individual's deployment display, and usable as a SQL expression
        (``TrackingEquipments.equipment_label``) to filter/sort at the DB level.
        """
        return "-".join(part for part in (self.provider_name, self.equipment_code) if part)

    @equipment_label.expression
    def equipment_label(cls):
        # concat_ws skips NULL arguments: no leading "-" without a provider name.
        return func.concat_ws("-", cls.provider_name, cls.equipment_code)

    @hybrid_property
    def organism_actors(self):
        """Organisms that own this equipment, through its digitiser and its referer.

        Mirrors TIndividuals.organism_actors so scope 2 behaves identically on
        both resources.
        """
        return [
            actor.id_organisme
            for actor in (self.digitiser, self.referer)
            if isinstance(actor, User)
        ]

    @classmethod
    def filter_by_scope(cls, query, scope, user=None):
        if user is None:
            user = g.current_user
        if scope == 0:
            query = query.where(false())
        elif scope in (1, 2):
            ors = [
                cls.id_digitiser == user.id_role,
                cls.id_referer == user.id_role,
            ]
            # if organism is None => do not filter on id_organism even if level = 2
            if scope == 2 and user.id_organisme is not None:
                ors.append(cls.digitiser.has(id_organisme=user.id_organisme))
                ors.append(cls.referer.has(id_organisme=user.id_organisme))
            query = query.where(or_(*ors))
        return query

    def has_instance_permission(self, scope):
        # Nothing
        if scope == 0:
            return False
        # All
        elif scope == 3:
            return True
        user = g.current_user
        # My data
        if scope == 1:
            return user == self.digitiser or user == self.referer
        # My company's data
        elif scope == 2 and user.id_organisme is not None:
            return user.id_organisme in self.organism_actors
