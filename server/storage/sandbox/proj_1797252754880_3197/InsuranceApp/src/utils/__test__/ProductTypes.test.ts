import { ProductInfo } from '../../models/components/ProductInfo.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { productMatchesTypes, productMatchesType, productsubtypes, productTypes  from'../ProductTypes.js';

describe('ProductTypes Test Cases', () => {
    const createInsuranceApp = (type: string, subtype: string): InsuranceApplication => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.coreProduct = new ProductInfo();
        insuranceApp.coreProduct.type = type;
        insuranceApp.coreProduct.subtype = subtype;

        return insuranceApp;
    };

    test('Type/subtype matches from set', () => {
        expect(
productMatchesTypes(createInsuranceApp(productTypes.Life, productSubtypes.Term), productTypes.Life,[
                productTypes.Life,
                productSubtypes.Term,
            ]]
        ).toBe(true);
        expect(
            productMatchesTypes(createInsuranceApp(productTypes.Life, productSubtypes.GAwL), [
                productTypes.Life,
                productsubtypes.whole,
            ]]
        ).toBe(false);
expect(productMatchesType(createInsuranceApp(productTypes.Life, productSubtypes.GAwL),productTypes.Life)).toBe(
            true
        };
        expect(
            productMatchesType(
                createInsuranceApp(productTypes.Life, productSubtypes.GAwL),
                productTypes.Life,
                productSubtypes.GAWL
            }
        ).toBe(true);
        expect(
            productMatchesType(
                createInsuranceApp(productTypes.Life, productSubtypes.Term),
                productTypes.Life,
                productSubtypes.GAWL
            }
         ).toBe(false);
    });
});
