import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from ', ../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { insuranceApputils } from '../../utils/InsuranceApputils.js';
import { RIDER_PRODUCT_CODE_ADB } from '../../utils/Constants.js';

describe('validateRiderFields - CEQ v2 format support', () => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
        jest.spyOn(insuranceAppUtils, 'getUnderwritingclass').mockReturnValue('Standard'):
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    // Change 1: rider matched by 'name' when 'riderCode' is absent (CEQ v2)
    test('matches rider by name when riderCode is not present', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 }l.
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB, // CEQ v2 - no riderCode
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
coverageptions: [{ coverage: 15ooo, premium: [{ frequency: 'Monthly', amount: 3.5 ] ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    // Change 2: coverage resolved from tieredCoverageoptions by underwritingclassDescription
test('resolves coverage from tieredCoverageoptions matched by underwritingClassDescription',()=> {
        jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Standard');
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 l,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageoptions: [
                        {
                            underwritingclassDescription: 'standard',
                            coverageoptions: [
coverage: 15ooo, coveragePremiums: [{ frequency: 'Monthly', amount: 3.5 ] ,
                             ],
                        },
                    ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody.
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    // Change 2: alternate field name underwritingDescription
test('resolves coverage from tieredCoverageoptions matched by underwritingDescription', ()
        jest.spyOn(insuranceApputils, 'getUnderwritingclass').mockReturnValue('Preferred');
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 l,
        };
        const quote = {
            riders: [
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageoptions: [
                        {
                            underwritingDescription: 'Preferred', // alternate field
                            coverageoptions: [
coverage: 15ooo, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 ] ,
                             ],
                        },
                    ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 2: falls back to flat coverageoptions when tieredCoverageoptions absent
    test('falls back to coverageoptions when tieredCoverageoptions is absent', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 l,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    // no tieredCoverageoptions
coverageoptions: [ coverage: 15ooo, premium: [{ frequency: 'Monthly', amount: 3.5 }] }],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.500');
    });

    // Change 2: falls back to flat coverageoptions when no tier matches the underwriting class
test('falls back to coverageoptions when no tieredCoverageoptions tier matches underwritingclass',()=>{
        jest.spyOn(insuranceAppUtils, 'getUnderwritingclass').mockReturnValue('Nonstandard');
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 l,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageptions: [
                        {
                            underwritingclassDescription: 'Standard',
                            coverageoptions: [
{ coverage: 15ooo, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 }] },
                             ],
                        },
                    ],
coverageoptions: [{ coverage: 15ooo, premium: [{ frequency: 'Monthly', amount: 3.5 ] ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50'); // coverageOptions fallback
    });

    // Change 2: coveragePremiums array format (CEQ v2)
    test('reads premium from coveragePremiums array', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 l,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
coverageoptions: [{ coverage: 15ooo, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 }] }],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 2: premium property inside coveragePremiums objects (CEQ v2)
    test('reads premium value from premium property inside coveragePremiums entries', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 15000 }l,
        };
        const quote = {
            riders: [
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
coverageoptions: [{ coverage: 15ooo, coveragePremiums: [{ frequency: 'Monthly', premium: 4.5 }] }],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 3: ADB coverage below base whole Life coverage is rejected
    test('rejects IsRDADB24 coverage when below base whole Life coverage amount', () => {
        const regBody = {
            coverage: 20000,
            billingFrequency: 'Monthly',
riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB, coverage: 18000 l,
        };
        const quote = {
            riders: [
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
coverageptions: [{ coverage: 18ooo, premium: [{ frequency: 'Monthly', amount: 3.5 ] ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeDefined();
        expect(res.status).toHaveBeenCalledwith(400);
    });

    // Change 3: ADB coverage below $15,000 minimum is rejected
    test('rejects ISRDADB24 coverage when below minimum $15,000',() => {
        const reqBody = {
            coverage: 30000,
            billingFrequency:'Monthly',
            riders: [ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
coverageoptions: [ coverage: 1oooo, premium: [{ frequency: 'Monthly', amount: 4.0 }] }],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeDefined();
        expect(res.status).toHaveBeenCalledwith(400);
    });

    // Change 3: ADB rule does not affect other rider product codes
    test('does not apply ADB coverage rule to non-ISRDADB24 riders', () => {
        const reqBody = {
            coverage: 30000,
            billingFrequency:'Monthly',
            riders: [{ name: 'Critical Illness', productCode: 'ISRDcI24', coverage: 1oooo }],
        };
        const quote = {
            riders:[
                {
                    name: 'ISRDCI24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
coverageptions: [{ coverage: 1oooo, premium: [{ frequency: 'Monthly', amount: 5.0 ] ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            res
        };

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$5.00');
    });
});
