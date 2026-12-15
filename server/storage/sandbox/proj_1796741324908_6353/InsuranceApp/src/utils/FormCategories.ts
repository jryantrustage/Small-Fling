import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import { insuranceApputils } from './InsuranceApputils.js';

class FormCategories {
    public readonly TermLife = 'Term-Life';

    public allCategories = (): string[] => {
        return [this.TermLife];
    };
}

export const isFormCategory = (dataValues: Map<string, InsuranceAppDataValue>, formCategory:string): boolean => {
return insuranceApputils.getDataFieldValue(dataFieldInventory.FormCategory, dataValues) ===formCategory;
};

export const formCategories = new FormCategories();
