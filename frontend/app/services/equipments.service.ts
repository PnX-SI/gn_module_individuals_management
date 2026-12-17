import { Injectable } from '@angular/core';
import { HttpHeaders, HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import { ConfigService } from '@geonature/services/config.service';
import { ModuleService } from '@geonature/services/module.service';
import { DataFormService } from '@geonature_common/form/data-form.service';

import {
  Equipment,
  CreateEquipmentDto,
  UpdateEquipmentDto,
  APIEquipmentFiltersParams,
} from '../models/equipments.models';
import {
  PaginatedItemCollection,
  APIPaginationParams,
  APISortParams,
} from '../models/common.models';
import { EQUIPMENTS_DEFAULT_SORT } from '../utils/constants.util';

@Injectable()
export class EquipmentsService {
  private _OBJECT_API: string;
  // Désactive l'interceptor global (MyCustomInterceptor) pour que le composant
  // puisse afficher un toast traduit à partir du code d'erreur backend.
  private _headers = new HttpHeaders({ 'not-to-handle': 'true' });

  constructor(
    private _http: HttpClient,
    private _config: ConfigService,
    private _moduleService: ModuleService,
    private _dataFormService: DataFormService
  ) {
    this._OBJECT_API = `${this._config.API_ENDPOINT}/${this._moduleService.currentModule.module_url}/equipments`;
  }

  getEquipments(
    params: APIPaginationParams & APIEquipmentFiltersParams
  ): Observable<PaginatedItemCollection<Equipment>> {
    let httpParams = new HttpParams();
    params.prop ??= EQUIPMENTS_DEFAULT_SORT.prop;
    params.dir ??= EQUIPMENTS_DEFAULT_SORT.dir;

    Object.keys(params).forEach((key) => {
      if (params[key] != null) {
        httpParams = httpParams.set(key, String(params[key]));
      }
    });

    return this._http.get<PaginatedItemCollection<Equipment>>(`${this._OBJECT_API}`, {
      params: httpParams,
    });
  }

  getEquipment(id_tracking_equipment: number): Observable<Equipment> {
    return this._http.get<Equipment>(`${this._OBJECT_API}/${id_tracking_equipment}`);
  }

  createOrUpdateEquipment(
    equipment: any,
    formAction: string,
    params: Record<string, string> = {}
  ): Observable<Equipment> {
    params['format'] = 'json';
    // Map form to Dto
    let payload: CreateEquipmentDto | UpdateEquipmentDto = {
      id_nomenclature_equipment_type: equipment.id_nomenclature_equipment_type,
      provider_name: equipment.provider_name,
      code: equipment.code,
      id_referer: equipment.id_referer.id_role,
      comment: equipment.comment,
    };

    if (formAction === 'ADD') {
      return this._http.post<Equipment>(`${this._OBJECT_API}`, payload, {
        params: params,
        headers: this._headers,
      });
    } else {
      payload = {
        ...payload,
        id_tracking_equipment: equipment.id_tracking_equipment,
      };
      return this._http.put<Equipment>(`${this._OBJECT_API}/${equipment.id_tracking_dequipment}`, payload, {
        params: params,
        headers: this._headers,
      });
    }
  }

  deleteEquipment(id: number): Observable<Equipment> {
    return this._http.delete<Equipment>(`${this._OBJECT_API}/${id}`);
  }

  /**
   * Export the equipments list in the given format, with the same filters and
   * sort currently applied to the list (no pagination: the backend exports
   * the whole filtered and sorted list, bounded by its own NB_MAX_EXPORT). Triggers a
   * browser download once the file is received.
   *
   * @param {string} format One of config.INDIVIDUALS_MANAGEMENT.EQUIPMENTS.EXPORT_FORMAT
   * @param {APIEquipmentFiltersParams & APISortParams} params Currently applied filters and sorts
   * @memberof EquipmentsService
   */
  exportEquipments(format: string, params: APIEquipmentFiltersParams & APISortParams): void {
    let httpParams = new HttpParams();
    Object.keys(params).forEach((key) => {
      if (params[key] != null && params[key] !== '') {
        httpParams = httpParams.set(key, String(params[key]));
      }
    });

    const source = this._http.post(`${this._OBJECT_API}/export/${format}`, null, {
      params: httpParams,
      observe: 'events',
      responseType: 'blob',
      reportProgress: true,
    });

    this._dataFormService.subscribeAndDownload(source, 'equipments', format);
  }
}
