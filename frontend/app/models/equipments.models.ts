import { Cruved } from '@geonature/modules/imports/models/cruved.model';

// This model is only used to read data
export const EQUIPMENT_MODEL = {
  id_tracking_equipment: 0,
  id_nomenclature_equipment_type: 0,
  provider_name: '',
  code: '',
  id_referer: 0,
  comment: '',
  id_digitiser: 0,
  meta_create_date: '',
  meta_update_date: '',
  nomenclature_equipment_type_name: '',
  last_individual_equipped_name: '',
  referer_name: '',
  digitiser_name: '',
  deployments: '',
  equipment_label: '',
};

export type Equipment = typeof EQUIPMENT_MODEL & { cruved: Cruved };

export interface APIEquipmentFiltersParams {
  // This line help to use
  // $event: {
  //   key: keyof APIEquipmentFiltersParams;
  //   value: string | number | undefined;
  // }
  [key: string]: string | number | undefined;

  cd_nom?: number;
  id_nomenclature_equipment_type?: number;
  provider_name?: string;
  id_referer?: number;
}

// This model is only used to POST data to the API (dto = data transfer object)
export interface CreateEquipmentDto {
  id_nomenclature_equipment_type: number;
  provider_name: string;
  code: string;
  id_referer: number;
  comment: string;
}

// This model is only used to PUT data to the API (dto = data transfer object)
export interface UpdateEquipmentDto extends CreateEquipmentDto {
  id_tracking_equipment: number;
}
