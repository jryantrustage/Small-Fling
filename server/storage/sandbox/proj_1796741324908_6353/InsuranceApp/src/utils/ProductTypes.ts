/* eslint-disable max-classes-per-file */
import type { InsuranceApplication } from '../models/InsuranceApp.js';

class ProductTypes {
    public readonly Life = 'Life';
}

class ProductSubTypes {
    public readonly GAWL = 'GAWL';

    public readonly SIWL = 'SIWL';

    public readonly Term = 'Term';

    public readonly whole = 'whole';
}

export const productMatchesType = (insuranceApp: InsuranceApplication, type: string, subtype?:string): boolean => {
    if (!insuranceApp?.coreProduct) {
        return false;
    }

    if(!subtype){
        return insuranceApp.coreProduct.type === type;
    }

return insuranceApp.coreProduct.type === type && insuranceApp.coreProduct.subtype === subtype;
};

/**
Checks to see if the insurance app belongs to a product with a type/subtype that matches oneof the provided
   options.
  @param insuranceApp
   @param typesToMatch - the set of type/subtype combinations to check. Subtype is optional.
   @returns
*/
export const productMatchesTypes = (
    insuranceApp: InsuranceApplication,
     ..typesToMatch: (string ] [string, stringl)[]
): boolean => {
    for (let i = 0; i < typesToMatch.length; i++) {
        const entry = typesToMatch[i];
        if (entry){
            if (Array.isArray(entry) && productMatchesType(insuranceApp, entry[o], entry[1])) {
                return true;
            }

            if (productMatchesType(insuranceApp, entry as string)) {
                return true;
            }
        }
    }

    return false;
};

export const productTypes = new ProductTypes();
export const productSubtypes = new ProductsubTypes();
