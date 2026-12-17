import { Injectable } from '@angular/core';
import { Resolve, ActivatedRouteSnapshot, RouterStateSnapshot } from '@angular/router';
import { Observable } from 'rxjs';

import { EquipmentsService } from '../services/equipments.service';
import { Equipment } from '../models/equipments.models';

@Injectable({
  providedIn: 'root',
})
export class EquipmentResolver implements Resolve<Equipment> {
  constructor(private _service: EquipmentsService) {}

  resolve(route: ActivatedRouteSnapshot, state: RouterStateSnapshot): Observable<Equipment> {
    return this._service.getEquipment(route.params.id_tracking_equipment);
  }
}
