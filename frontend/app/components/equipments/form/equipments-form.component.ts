import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Location } from '@angular/common';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { TranslateService } from '@ngx-translate/core';

import { CommonService } from '@geonature_common/service/common.service';
import { ModuleService } from '@geonature/services/module.service';

import { ErrorHandlerService } from '../../../services/errors-handler.service';
import { FormConstraint, AccessResult } from '../../../models/common.models';
import { Equipment } from '../../../models/equipments.models';
import { EQUIPMENTS_FORM_CONSTRAINTS } from '../../../utils/constants.util';
import { EquipmentsService } from '../../../services/equipments.service';

@Component({
  selector: 'gn-individuals-management-equipments-form',
  templateUrl: 'equipments-form.component.html',
  standalone: false,
})
export class EquipmentsFormComponent implements OnInit {
  public equipmentId!: number;
  public formAction!: string;
  public form!: FormGroup;
  public formConstraints: Record<string, FormConstraint> = EQUIPMENTS_FORM_CONSTRAINTS;
  public datatable!: Equipment;
  public allowedToSave: AccessResult = { id: 0, access: false, message: null };

  constructor(
    private _route: ActivatedRoute,
    private _router: Router,
    private _translate: TranslateService,
    private _commonService: CommonService,
    private _module: ModuleService,
    private _fb: FormBuilder,
    private _service: EquipmentsService,
    private _location: Location,
    private _errorHandler: ErrorHandlerService
  ) {}

  ngOnInit(): void {
    // Form initialization
    this.form = this._fb.group({
      id_tracking_equipment: [null],
      id_nomenclature_equipment_type: [null, Validators.required],
      code: [
        null,
        [
          Validators.required,
          Validators.maxLength(this.formConstraints.code.maxLength),
          Validators.pattern(this.formConstraints.code.pattern),
        ],
      ],
      provider_name: [
        null,
        [
          Validators.maxLength(this.formConstraints.provider_name.maxLength),
          Validators.pattern(this.formConstraints.provider_name.pattern),
        ],
      ],
      id_referer: [null, Validators.required],
      comment: [
        null,
        [
          Validators.maxLength(this.formConstraints.comment.maxLength),
          Validators.pattern(this.formConstraints.comment.pattern),
        ],
      ],
    });

    // Patch the form with the datatable resolver
    this._route.data.subscribe(({ datatable }) => {
      if (datatable && datatable['id_tracking_equipment']) {
        this.datatable = datatable;
        this.equipmentId = datatable['id_tracking_equipment'];
        this.formAction = 'EDIT';
        this.patchForm(datatable);
      } else {
        this.formAction = 'ADD';
      }
    });

    // To be sure to wait translations before setting permissions
    this._translate
      .get([
        'IndividualsManagement.ApiErrors.InsufficientPermissions',
        'IndividualsManagement.Errors.FormInvalid',
        'IndividualsManagement.Errors.FormNotModified',
      ])
      .subscribe(() => {
        this._setPermissions(this.datatable);
      });

    this.form.valueChanges.subscribe(() => {
      this._setPermissions(this.datatable);
    });
  }

  patchForm(equipment: any): void {
    /// Modifier par : Equipment au lieu de any et faire le mapping si besoin
    this.form.patchValue(equipment, { emitEvent: false });

    this.form.patchValue(
      {
        id_nomenclature_equipment_type: equipment.nomenclature_equipment_type.id_nomenclature,
        id_referer: equipment.referer,
      },
      { emitEvent: false }
    );
  }

  onSave(): void {
    const equipment = this.form.getRawValue();

    this._service.createOrUpdateEquipment(equipment, this.formAction).subscribe({
      next: (res) => {
        const successKey =
          this.formAction === 'ADD'
            ? 'IndividualsManagement.Equipments.Messages.Added'
            : 'IndividualsManagement.Equipments.Messages.Edited';
        this._commonService.translateToaster('info', successKey, { id: this.equipmentId });
        this.form.markAsPristine();
        this._location.back();
      },
      error: (err) => {
        this._errorHandler.handleHttpError(
          err,
          { id: this.equipmentId },
          'IndividualsManagement.Equipments.ApiErrors'
        );
      },
    });
  }

  /**
   * Call on cancel event: redirect on equipments list
   *
   * @memberof EquipmentsFormComponent
   */
  onCancel(): void {
    this._router.navigate(['/individuals_management/equipments']);
  }

  /**
   * Set save permissions
   *
   * @private
   * @param {Equipment} datatable
   * @memberof EquipmentsFormComponent
   */
  private _setPermissions(datatable: Equipment): void {
    // Save Access
    if (datatable) {
      // Edit mode
      this.allowedToSave = {
        id: datatable.id_tracking_equipment ? datatable.id_tracking_equipment : 0,
        access: datatable.cruved?.U ?? false,
        message:
          (datatable.cruved?.U ?? false)
            ? null
            : this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions'),
      };
    } else {
      // Add mode
      const currentObject = this._module.currentModule.module_objects['EQUIPMENTS'];
      this.allowedToSave = {
        id: 0,
        access: currentObject?.cruved?.C == 0 ? false : true,
        message:
          currentObject?.cruved?.C == 0
            ? this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions')
            : null,
      };
    }

    if (this.allowedToSave.access) {
      if (!this.form.valid) {
        this.allowedToSave.access = false;
        this.allowedToSave.message = this._translate.instant('IndividualsManagement.Errors.FormInvalid');
      } else if (this.formAction === 'EDIT' && !this.form.dirty) {
        this.allowedToSave.access = false;
        this.allowedToSave.message = this._translate.instant('IndividualsManagement.Errors.FormNotModified');
      }
    }
  }
}
