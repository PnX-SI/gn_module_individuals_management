import { Routes } from '@angular/router';

import { MainComponent } from './components/main/main.component';
import { MapListComponent } from './components/map-list/map-list.component';

import { IndividualsMapListComponent } from './components/individuals/map-list/individuals-map-list.component';
import { IndividualResolver } from './resolvers/individuals.resolver';
import { IndividualsInfoComponent } from './components/individuals/info/individuals-info.component';
import { IndividualsFormComponent } from './components/individuals/form/individuals-form.component';

import { ObservationsMapListComponent } from './components/observations-map-list/observations-map-list.component';

import { EquipmentsListComponent } from './components/equipments/list/equipments-list.component';
import { EquipmentsInfoComponent } from './components/equipments/info/equipments-info.component';
import { EquipmentsFormComponent } from './components/equipments/form/equipments-form.component';
import { EquipmentResolver } from './resolvers/equipments.resolver';

export const routes: Routes = [
  {
    path: '',
    component: MainComponent,
    children: [
      {
        path: '',
        redirectTo: 'individuals',
        pathMatch: 'full',
      },
      {
        path: 'individuals',
        component: IndividualsMapListComponent,
      },
      {
        path: 'individuals/info/:id_individual',
        component: IndividualsInfoComponent,
        resolve: { datatable: IndividualResolver },
      },
      {
        path: 'individuals/form',
        component: IndividualsFormComponent,
      },
      {
        path: 'individuals/form/:id_individual',
        component: IndividualsFormComponent,
        resolve: { datatable: IndividualResolver },
      },
      {
        path: 'observations',
        component: ObservationsMapListComponent,
      },
      {
        path: 'equipments',
        component: EquipmentsListComponent,
      },
      {
        path: 'equipments/form',
        component: EquipmentsFormComponent,
      },
      {
        path: 'equipments/form/:id_tracking_equipment',
        component: EquipmentsFormComponent,
        resolve: { datatable: EquipmentResolver },
      },
      {
        path: 'equipments/info/:id_tracking_equipment',
        component: EquipmentsInfoComponent,
        resolve: { datatable: EquipmentResolver },
      },
    ],
  },
];
