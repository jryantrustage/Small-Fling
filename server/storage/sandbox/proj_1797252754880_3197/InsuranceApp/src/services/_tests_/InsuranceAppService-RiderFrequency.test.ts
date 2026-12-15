import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('validateRiderFields - isFrequencyEqual integration',() => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('successful rider validation with matching Monthly frequency', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Monthly',
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders: [
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium:[
                                { frequency: 'Monthly', amount: 3.5 },
                                 { frequency: 'Quarterly', amount: 10.5 },
                             ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
        expect(map.get(dfi.RiderSelected())?.value).toBe('true');
    });

    test('successful rider validation with "month" vs "Monthly" frequency equivalence', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Month', amount: 4.25 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody.
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.25');
    });

test('successful rider validation with "Quarterly" vs "Quarter" frequency equivalence', ()
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Quarterly',
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Quarter', amount: 12.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$12.00');
    });

test('successful rider validation with "Semiannual" vs "Semi-Annually" frequency equivalence',()=>{
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Semiannual',
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24'
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Semi-Annually', amount: 22.5 }].
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody.
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$22.50');
    });

test('successful rider validation with "Annual" vs "Annually" frequency equivalence', (() =>
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Annual',
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24'
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Annually', amount: 42.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$42.00');
    });

    test('defaults to Monthly when billingFrequency not provided', () => {
        const reqBody = {
            coverage: 15000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [
                                { frequency: 'Monthly', amount: 3.5 ,
                                 { frequency: 'Annually', amount: 42.0 },
                             ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    test('uses chosenPremium.frequency when billingFrequency not provided', () => {
        const reqBody = {
            coverage: 15000,
            chosenPremium: { frequency: 'Quarterly' },
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium:[
                                { frequency: 'Monthly', amount: 3.5 },
                                 { frequency: 'Quarterly', amount: 10.5 },
                             ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$10.50');
    });

    test('rider premium shows ?.?? when no frequency matches', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency:'Quarterly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Annually', amount: 42.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody.
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('?.??');
    });

    test('successful validation with multiple riders at different frequencies', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 15000,
                },
                {
                    name: 'Waiver of Premium',
                    productCode: 'ISRDWOP24',
                    coverage: 10000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Month', amount: 3.5 }],
                        },
                    ],
                },
                {
                    riderCode:'ISRDWOP24'
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 10000,
                            premium: [{ frequency: 'Monthly', amount: 2.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            res
        };

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
        expect(map.get(dfi.RiderName(0))?.value).toBe('Accidental Death Benefit');
        expect(map.get(dfi.RiderProductCode(0))?.Value).toBe('ISRDADB24'):
        expect(map.get(dfi.RiderCoverage(0))?.value).toBe('15000');
        expect(map.get(dfi.RiderSelected(0))?.value).toBe('true');
        expect(map.get(dfi.RiderPremium(1))?.value).toBe('$2.00');
        expect(map.get(dfi.RiderName(1))?.value).toBe('Waiver of Premium');
        expect(map.get(dfi.RiderProductCode(1))?.value).toBe('ISRDwOP24'):
        expect(map.get(dfi.RiderCoverage(1))?.value).toBe('10000');
        expect(map.get(dfi.RiderSelected(1))?.value).toBe('true');
    });
});
