import { ViewEncapsulation, Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { TranslateService } from '@ngx-translate/core';

import { ConfigService } from '@geonature/services/config.service';
import { CommonService } from '@geonature_common/service/common.service';

import { DATATABLE_CONFIG } from '../../../utils/constants.util';
import { Equipment } from '../../../models/equipments.models';
import { Deployment } from '../../../models/deployments.models';
import { Column, AccessResult } from '../../../models/common.models';
import { EquipmentsService } from '../../../services/equipments.service';

@Component({
  selector: 'gn-individuals-management-equipments-info',
  templateUrl: 'equipments-info.component.html',
  styleUrls: ['equipments-info.component.scss'],
  // SCSS used only in this component and not in the global CSS
  encapsulation: ViewEncapsulation.None,
  standalone: false,
})
export class EquipmentsInfoComponent implements OnInit {
  public datatable!: Equipment;
  public deploymentsColumns: Column<Deployment>[] = [];
  public rowHeight: number = DATATABLE_CONFIG.TABLE_ROW_HEIGHT;
  public allowedToDelete: AccessResult = { id: 0, access: false, message: null };
  public allowedToEdit: AccessResult = { id: 0, access: false, message: null };
  private _equipmentId!: number;

  constructor(
    private _config: ConfigService,
    private _commonService: CommonService,
    private _route: ActivatedRoute,
    private _router: Router,
    private _translate: TranslateService,
    private _service: EquipmentsService
  ) {}

  ngOnInit(): void {
    // First initialisation of the table with the resolver data, to display something while waiting for translations to load and avoid having an empty table at the beginning
    this._route.data.subscribe(({ datatable }) => {
      this.datatable = datatable;
      this._equipmentId = datatable.id_tracking_equipment;

      // If they're deployments to display, create the columns table for ngx-datatable with translated fields
      if (datatable.deployments?.length > 0) {
        const props = this._config.INDIVIDUALS_MANAGEMENT.EQUIPMENTS
          .DEPLOYMENT_LIST_COLUMNS as (keyof Deployment)[];

        forkJoin(
          props.map((prop) => this._translate.get(`IndividualsManagement.Deployments.Fields.${prop}`))
        ).subscribe((translations) => {
          this.deploymentsColumns = props.map((prop, name) => ({
            prop: prop,
            name: translations[name],
          }));
        });
      } else {
        datatable.deployments = [];
      }
    });

    // To be sure to wait translations before setting permissions
    this._translate
      .get(['IndividualsManagement.ApiErrors.InsufficientPermissions', 'IndividualsManagement.ApiErrors.HasDeployment'])
      .subscribe(() => {
        this._setPermissions(this.datatable);
      });
  }

  onDelete(): void {
    this._service.deleteEquipment(this._equipmentId).subscribe({
      next: (res) => {
        this._commonService.translateToaster('info', 'IndividualsManagement.Equipments.Messages.Deleted', {
          id: this._equipmentId,
        });
        this._router.navigate(['/individuals/equipments']);
      },
      error: (err) => {
        const msg = err.name + ':' + err.message || JSON.stringify(err);
        this._commonService.translateToaster('error', 'IndividualsManagement.Equipments.Errors.DeletedNOK', {
          id: this._equipmentId,
          error: msg,
        });
      },
    });
  }

  /**
   * Set edit and delete permissions
   *
   * @private
   * @param {Equipment} datatable Equipment object to set button access
   * @memberof EquipmentsInfoComponent
   */
  private _setPermissions(datatable: Equipment) {
    // Edit Access
    this.allowedToEdit = {
      id: datatable.id_tracking_equipment,
      access: datatable.cruved?.U ?? false,
      message:
        (datatable.cruved?.U ?? false)
          ? null
          : this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions'),
    };

    // Delete access
    this.allowedToDelete = {
      id: datatable.id_tracking_equipment,
      access: datatable.cruved?.D ?? false,
      message:
        (datatable.cruved?.D ?? false)
          ? null
          : this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions'),
    };

    // Check if equipment has deployments, if yes : no access
    if (this.allowedToDelete.access && datatable.deployments?.length > 0) {
      this.allowedToDelete.access = false;
      this.allowedToDelete.message = this._translate.instant('IndividualsManagement.ApiErrors.HasDeployment');
    }
  }
}
