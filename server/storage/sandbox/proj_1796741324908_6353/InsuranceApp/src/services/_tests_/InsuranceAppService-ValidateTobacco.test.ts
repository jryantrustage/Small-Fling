import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';

describe('mapCommonRequestFieldsToApp',()=>{
    beforeEach(() => {
        jest.resetAllMocks();
    });

    test('mapCommonRequestFieldsToApp - TAwL - maps tobaccoUse as boolean to string', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(regBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccouse).toBe('true');
    });

    test('mapCommonRequestFieldsToApp - TAwL - maps tobaccoUse as string to string', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccouse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(regBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccouse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - TAwL - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: undefined,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(regBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAwL - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAwL - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(regBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingclass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAwL - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccouse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct):
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingclass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAwL - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccouse: 'true',
            billingMethod:'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct)
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Tobacco');
    });

// Test for NoN-TAwL (any product can be used that has only Standard and Preferred underwriting)

test('mapCommonRequestFieldsToApp - SITERM B1 - maps tobaccoUse as boolean to string', ()
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccouse).toBe('true');
    });

test('mapCommonRequestFieldsToApp - SITERM B1 - maps tobaccoUse as string to string', () =>
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: undefined,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1L - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(regBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccouse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccouse: 'true',
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - maps tobaccoUse as boolean to string', ()
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: true,
            billingMethod:'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct):
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccouse).toBe('true');
    });

test('mapCommonRequestFieldsToApp - SITERM B2 - maps tobaccoUse as string to string', () =>
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccouse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.Tobaccouse)?.value;
        expect(tobaccouse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: undefined,
            billingMethod:'CreditCard',
            billingFrequency:'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccouse: 'true',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.startAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Tobacco');
    });
});
