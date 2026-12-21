import { Component, OnInit, OnDestroy } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { Subject, BehaviorSubject, Observable } from 'rxjs';
import { takeUntil, filter } from 'rxjs/operators';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';

import { ConfigService } from '@geonature/services/config.service';
import { CommonService } from '@geonature_common/service/common.service';
import { ModuleService } from '@geonature/services/module.service';

import { ErrorHandlerService } from '../../../services/errors-handler.service';
import {
  Equipment,
  APIEquipmentFiltersParams,
  EQUIPMENT_MODEL,
} from '../../../models/equipments.models';
import {
  APISortParams,
  PaginatedItemCollection,
  APIPaginationParams,
  AccessResult,
} from '../../../models/common.models';
import { EquipmentsService } from '../../../services/equipments.service';
import { EQUIPMENTS_DEFAULT_SORT, DATATABLE_CONFIG } from '../../../utils/constants.util';
import { ModalComponent } from '../../modal/modal.component';

@Component({
  selector: 'gn-individuals-management-equipments-list',
  templateUrl: 'equipments-list.component.html',
  standalone: false,
})
export class EquipmentsListComponent implements OnInit, OnDestroy {
  public availableColumnsParams = EQUIPMENT_MODEL;
  public displayedColumnsParams: string[] = [];
  private _datatable$ = new BehaviorSubject<PaginatedItemCollection<Equipment> | null>(null);
  public datatable$: Observable<PaginatedItemCollection<Equipment>> = this._datatable$.pipe(
    filter((data): data is PaginatedItemCollection<Equipment> => data !== null)
  );
  public nbRowsToDisplay = DATATABLE_CONFIG.PER_PAGE_OPTION;
  public fieldsTranslation = 'IndividualsManagement.Equipments.Fields';
  public allowedToEdit: Record<number, AccessResult> = {};
  public allowedToDelete: Record<number, AccessResult> = {};
  public allowedToAdd: AccessResult = { id: 0, access: false, message: null };
  public selectedRow!: Equipment;
  private _destroy$ = new Subject<void>();
  private _APIPaginationParams: APIPaginationParams = {
    page: 1,
    per_page: this.nbRowsToDisplay,
  };
  public APISortParams: APISortParams = EQUIPMENTS_DEFAULT_SORT;
  private _APIFiltersParams: APIEquipmentFiltersParams = {};
  public exportFormats: string[] = [];

  constructor(
    private _config: ConfigService,
    private _equipmentService: EquipmentsService,
    private _commonService: CommonService,
    private _module: ModuleService,
    private _activatedRoute: ActivatedRoute,
    private _router: Router,
    private _ngbModal: NgbModal,
    private _errorHandler: ErrorHandlerService,
    private _translate: TranslateService
  ) {}

  ngOnInit(): void {
    this.displayedColumnsParams =
      this._config.INDIVIDUALS_MANAGEMENT?.EQUIPMENTS?.LIST_COLUMNS ?? [];
    this.nbRowsToDisplay =
      this._config.INDIVIDUALS_MANAGEMENT?.EQUIPMENTS?.DEFAULT_PAGE_SIZE ??
      DATATABLE_CONFIG.PER_PAGE_OPTION;
    this.exportFormats = this._config.INDIVIDUALS_MANAGEMENT?.EQUIPMENTS?.EXPORT_FORMAT ?? [];
    this._loadData();

    // To be sure to wait translations before setting permissions
    this._translate
      .get([
        'IndividualsManagement.Equipments.Titles.Delete',
        'IndividualsManagement.Equipments.Fields.provider_name',
        'IndividualsManagement.Equipments.Fields.code',
        'IndividualsManagement.ApiErrors.InsufficientPermissions',
        'IndividualsManagement.ApiErrors.HasDeployment',
      ])
      .subscribe(() => {
        this._setPermissions();
      });
  }

  ngOnDestroy() {
    this._destroy$.next();
    this._destroy$.complete();
  }

  onPage($event: any): void {
    this._APIPaginationParams = {
      page: Number($event.offset ?? 0) + 1,
      per_page: Number($event.limit),
    };

    this._loadData();
  }

  onSort($event: any): void {
    this._APIPaginationParams = {
      page: 1,
      per_page: this.nbRowsToDisplay,
    };
    this.APISortParams = {
      prop: $event.sorts[0].prop,
      dir: $event.sorts[0].dir,
    };

    this._loadData();
  }

  /**
   * Perform the add action
   *
   * @memberof EquipmentsListComponent
   */
  onAdd(): void {
    this._router.navigate(['form'], { relativeTo: this._activatedRoute });
  }

  /**
   * Perform the info action for the given row
   *
   * @param {*} $event
   * @memberof EquipmentsListComponent
   */
  onInfo($event: any): void {
    this._router.navigate(['info', $event.id_tracking_equipment], {
      relativeTo: this._activatedRoute,
    });
  }

  /**
   * Perform the edit action for the given row
   *
   * @param {*} $event
   * @memberof EquipmentsListComponent
   */
  onEdit($event: any): void {
    this._router.navigate(['form', $event.id_tracking_equipment], {
      relativeTo: this._activatedRoute,
    });
  }

  /**
   * Open the delete modal
   *
   * @param {*} $event Current row
   * @param {TemplateRef<any>} template Delete modal Template reference
   * @memberof EquipmentsListComponent
   */
  openDeleteModal($event: any) {
    this.selectedRow = $event;
    const modalRef = this._ngbModal.open(ModalComponent);

    modalRef.componentInstance.title = this._translate.instant(
      'IndividualsManagement.Equipments.Titles.Delete',
      { id: this.selectedRow.id_tracking_equipment }
    );
    modalRef.componentInstance.bodyHTML = `
      ${this._translate.instant('IndividualsManagement.Equipments.Fields.provider_name')} : ${this.selectedRow.provider_name}<br>
      ${this._translate.instant('IndividualsManagement.Equipments.Fields.code')} : ${this.selectedRow.code}
    `;
    modalRef.componentInstance.validateButtonType = 'delete';
    modalRef.componentInstance.validate.subscribe((id: number) => {
      this._onDelete();
    });
  }

  onFilters(
    $event: { key: keyof APIEquipmentFiltersParams; value: string | number | undefined } | null
  ): void {
    if (!$event) {
      this._APIFiltersParams = {};
    } else {
      if ($event.value != null) {
        this._APIFiltersParams[$event.key] = $event.value;
        this._APIPaginationParams['page'] = 1;
      }
    }
    this._loadData();
  }

  /**
   * Export the equipments list in the given format, with the filters and sort
   * currently applied to the list (not the pagination: the export always
   * covers the whole filtered list).
   *
   * @param {string} format
   * @memberof EquipmentsListComponent
   */
  onExport(format: string): void {
    const APIParams = {
      ...this._APIFiltersParams,
      ...this.APISortParams,
    };
    this._equipmentService.exportEquipments(format, APIParams);
  }

  private _onDelete(): void {
    if (this.selectedRow) {
      const selectedId = this.selectedRow.id_tracking_equipment;
      this._equipmentService.deleteEquipment(selectedId).subscribe({
        next: (res) => {
          this._commonService.translateToaster(
            'info',
            'IndividualsManagement.Equipments.Messages.Deleted',
            {
              id: selectedId,
            }
          );
          this._loadData();
        },
        error: (err) => {
          this._errorHandler.handleHttpError(
            err,
            { id: selectedId },
            'IndividualsManagement.Equipments.ApiErrors'
          );
        },
      });
    }
  }

  private _loadData(): void {
    const APIParams = {
      ...this._APIPaginationParams,
      ...this._APIFiltersParams,
    };
    this._equipmentService
      .getEquipments(APIParams)
      .pipe(takeUntil(this._destroy$))
      .subscribe((data) => {
        this._datatable$.next(data);
        this._setPermissions();
      });
  }

  /**
   * Set the allowToDelete and allowToEdit variables considering the item cruved.
   * Else, for each item id, if a deployment exists
   * set the corresponding array entry to false, else to true
   *
   * @private
   * @param {PaginatedItemCollection<Equipment>} data
   * @memberof EquipmentsListComponent
   */
  private _setPermissions(): void {
    this.datatable$.subscribe((datatable) => {
      if (!datatable.items) {
        return;
      }
      this.allowedToDelete = {};
      this.allowedToEdit = {};

      // Add access
      const currentObject = this._module.currentModule.module_objects['EQUIPMENTS'];
      this.allowedToAdd = {
        id: 0,
        access: currentObject?.cruved?.C == 0 ? false : true,
        message:
          currentObject?.cruved?.C == 0
            ? this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions')
            : null,
      };

      datatable.items.forEach((item: Equipment) => {
        // Edit access
        this.allowedToEdit[item.id_tracking_equipment] = {
          id: item.id_tracking_equipment,
          access: item.cruved?.U ?? false,
          message:
            (item.cruved?.U ?? false)
              ? null
              : this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions'),
        };

        // Delete access
        this.allowedToDelete[item.id_tracking_equipment] = {
          id: item.id_tracking_equipment,
          access: item.cruved?.D ?? false,
          message:
            (item.cruved?.D ?? false)
              ? null
              : this._translate.instant('IndividualsManagement.ApiErrors.InsufficientPermissions'),
        };

        // Not allowed to delete if deployments exists
        if (
          this.allowedToDelete[item.id_tracking_equipment].access &&
          item.last_individual_equipped_name != null
        ) {
          this.allowedToDelete[item.id_tracking_equipment].access = false;
          this.allowedToDelete[item.id_tracking_equipment].message = this._translate.instant(
            'IndividualsManagement.ApiErrors.HasDeployment'
          );
        }
      });
    });
  }
}
