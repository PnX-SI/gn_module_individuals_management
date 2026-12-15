from geonature.utils.env import DB
from flask import g
from pypnnomenclature.models import TNomenclatures
from pypnnomenclature.utils import NomenclaturesMixin
from geonature.core.gn_monitoring.models import TIndividuals
from pypnusershub.db.models import User
from sqlalchemy.dialects.postgresql import JSONB

from .equipments import TrackingEquipments


class IndividualDeployments(NomenclaturesMixin, DB.Model):
    __tablename__ = "t_individual_deployments"
    __table_args__ = {"schema": "gn_individual"}

    id_deployment = DB.Column(
        "id_deployment",
        DB.Integer,
        primary_key=True,
        autoincrement=True,
    )

    id_individual = DB.Column(
        "id_individual",
        DB.Integer,
        DB.ForeignKey(TIndividuals.id_individual),
        nullable=False,
    )

    id_nomenclature_deployment_location = DB.Column(
        "id_nomenclature_deployment_location",
        DB.Integer,
        DB.ForeignKey(TNomenclatures.id_nomenclature),
        nullable=False,
    )

    id_tracking_equipment = DB.Column(
        "id_tracking_equipment",
        DB.Integer,
        DB.ForeignKey(TrackingEquipments.id_tracking_equipment),
        nullable=False,
    )

    install_date = DB.Column(
        "install_date",
        DB.DateTime,
        nullable=True,
    )

    removal_date = DB.Column(
        "removal_date",
        DB.DateTime,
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
        DB.ForeignKey(User.id_role),
        nullable=True,
    )

    meta_create_date = DB.Column(
        "meta_create_date",
        DB.DateTime,
        nullable=True,
    )

    meta_update_date = DB.Column(
        "meta_update_date",
        DB.DateTime,
        nullable=True,
    )

    # Relationships

    individual = DB.relationship(
        TIndividuals,
        primaryjoin=TIndividuals.id_individual == id_individual,
        foreign_keys=[id_individual],
        lazy="select",
        back_populates="deployments",
    )

    tracking_equipment = DB.relationship(
        TrackingEquipments,
        primaryjoin=TrackingEquipments.id_tracking_equipment == id_tracking_equipment,
        foreign_keys=[id_tracking_equipment],
        lazy="select",
        back_populates="deployments",
    )

    nomenclature_deployment_location = DB.relationship(
        TNomenclatures,
        primaryjoin=(TNomenclatures.id_nomenclature == id_nomenclature_deployment_location),
        foreign_keys=[id_nomenclature_deployment_location],
        lazy="select",
    )

    digitiser = DB.relationship(
        User,
        primaryjoin=(User.id_role == id_digitiser),
        foreign_keys=[id_digitiser],
        lazy="select",
    )

    @classmethod
    def register_individual_backref(cls):
        """Attaches TIndividuals.deployments from the module side, once both classes exist."""
        if not hasattr(TIndividuals, "deployments"):
            TIndividuals.deployments = DB.relationship(
                cls,
                primaryjoin=cls.id_individual == TIndividuals.id_individual,
                foreign_keys=[cls.id_individual],
                lazy="select",
                viewonly=True,
            )

    def has_instance_permission(self, scope):
        if scope == 0:
            return False
        elif scope in (1, 2):
            return g.current_user == self.digitiser
        elif scope == 3:
            return True
