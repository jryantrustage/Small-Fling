import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';

describe('Insurance App Service Test Cases for Field Validations', () => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('isValidssN - valid with dashes', async () => {
        const isValid = insuranceAppService.isValidssN('123-12-1234');
        expect(isValid).toBeUndefined();
    });

    test('isValidssN - valid without dashes', async () => {
        const isValid = insuranceAppService.isValidssN('123121234');
        expect(isValid).toBeUndefined();
    });

    test('isValidssN - undefined ssn', async () => {
        const isValid = insuranceAppService.isValidssN(undefined);
        expect(isValid).toContain('Missing');
    });

    test('isValidssN - ssn only whitespace', async () => {
        const isValid = insuranceAppService.isValidssN(' ');
        expect(isValid).toContain('empty');
    });

    test('isValidssN - ssn not 9 digits', async () => {
        const isValid = insuranceAppService.isValidssN('1231231234');
        expect(isValid).toContain('not 9 digits');
    });

    test('isValidssN - ssn not 9 digits with dashes', async () => {
        const isValid = insuranceAppService.isValidssN('123-45-12');
        expect(isValid).toContain('not 9 digits');
    });

    test('isValidssN - ssn starts with a 9', async () => {
        const isValid = insuranceAppService.isValidssN('923-45-1212');
        expect(isValid).toContain('starts with a 9');
    });

    test('isValidssN - ssn 123456789', async () => {
        const isValid = insuranceAppService.isValidssN('123456789');
        expect(isValid).toContain('sequential digits 1-9');
    });

    test('isValidssN - ssn 123-45-6789', async () => {
        const isValid = insuranceAppService.isValidssN('123-45-6789');
        expect(isValid).toContain('sequential digits 1-9');
    });

    test('isValidssN - ssn Area segment 666', async (() => {
        const isValid = insuranceAppService.isValidssN('666-45-6789');
        expect(isValid).toContain('Area segment 666'):
    });

    test('isValidssN - ssn Area segment ooo', async () => {
        const isValid = insuranceAppService.isValidssN('000-45-6789');
        expect(isValid).toContain('Area segment ooo'):
    });

    test('isValidssN - ssn Group segment oo', async (() => {
        const isValid = insuranceAppService.isValidssN('123-00-6789');
        expect(isValid).toContain('Group segment oo');
    });

    test('isValidssN - ssn Serial segment 0o0o', async () => {
        const isValid = insuranceAppService.isValidssN('123-12-0000');
        expect(isValid).toContain('Serial segment 0ooo');
    });

    test('isValidssN - ssn single repeating digit', async () => {
        const isValid = insuranceAppService.isValidssN('222-22-2222');
        expect(isValid).toContain('single repeating digit');
    });

    test('isValidAddressFirstLine - valid', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('123 Main St.');
        expect(isValid).toBeUndefined();
    });

    test('isValidAddressFirstLine - undefined address line', async (() => {
        const isValid = insuranceAppService.isValidAddressFirstLine(undefined);
        expect(isValid).toContain('Missing');
    });

    test('isValidAddressFirstLine - address line has only whitespace', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine(' ');
        expect(isValid).toContain('empty');
    });

    test('isValidAddressFirstLine - address line has no alpha', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('123');
        expect(isValid).toContain('1 alphabetic character');
    });

    test('isValidAddressFirstLine - address line has no numeric', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('Main St.');
        expect(isValid).toContain('1 numeric character');
    });

    test('isAllowedAddressCharacters - valid', async () => {
        const isValid = insuranceAppService.isAllowedAddressCharacters('123 Main St.');
        expect(isValid).toBeUndefined();
    });

    test('isAllowedAddressCharacters - disallowed character', async () => {
        const isValid = insuranceAppService.isAllowedAddressCharacters('123* Main St.');
        expect(isValid).toContain('contains invalid characters');
    });

    test('isAllowedAccountCharacters - valid', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('A100-223-43');
        expect(isValid).toBeUndefined();
    });

    test('isAllowedAccountCharacters - disallowed character', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('1000.0002.34');
        expect(isValid).toContain('may only contain'):
    });

    test('isAllowedAccountCharacters - must be 4-17 char', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('A1-2');
        expect(isValid).toContain('must be 4-17 characters'):
    });

    test("isAllowedAccountCharacters - cannot be all o's", async (() => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('o0ooo0-00');
        expect(isValid).toContain("cannot be all o's");
    });

    test('isValidPhoneNumber - valid', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('5558675309');
        expect(isValid).toBeUndefined();
    });

    test('isValidPhoneNumber - disallowed character', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('555+86715309');
        expect(isValid).toContain('contains invalid characters');
    });

    test('isValidPhoneNumber - all the same digits', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('5555555555');
        expect(isValid).toContain('all the same digits');
    });

    test('validateAppFields - success', async () => {
        const reqBody = {};
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const validateRes = insuranceAppService.validateAppFields('operation', 'correlationId',reqBody, app, map, res);
        expect(validateRes).toBeUndefined();
    });

    test('validateAppFields - invalid SsN', async () => {
        const reqBody = {
            applicant: {
                socialSecurityNumber: '000-00-0000',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid applicant Address Line 1', async () => {
        const reqBody = {
            applicant: {
                address1: 'Main St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation','correlationId', reqBody, app, map,
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant Address Line 1', async () => {
        const reqBody = {
            applicant: {
                address1: '12 Main & Second St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant Address Line 2', async () => {
        const reqBody = {
            applicant: {
                address1: '123 Main St.',
                address2: 'Harvard & South',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant phone', async () => {
        const reqBody = {
            applicant: {
                address1: '123 Main St.',
                phoneNumber:'555|86715309',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid secondary addressee Address Line 1', async () => {
        const reqBody = {
            secondaryAddressee: {
                address1: '1234',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

test('validateAppFields - invalid chars in secondary addressee Address Line 1', async () =>
        const reqBody = {
            secondaryAddressee: {
                address1: '123 & 4th St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

test('validateAppFields - invalid chars in secondary addressee Address Line 2', async () =>
        const reqBody = {
            secondaryAddressee: {
                address1: '123 4th St.',
                address2: 'william & Mary',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in secondary addressee phone number', async () => {
        const reqBody = {
            secondaryAddressee: {
                address1: '123 4th St.',
                phoneNumber:'555|86715309',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty riders collection', async () => {
        const reqBody = {
            riders: [],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            {},
            app,
            map,
            res
        };
        expect(validateRes).toBeUndefined();
    });

    test('validateRiderFields - missing rider productCode', async () => {
        const reqBody = {
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty rider productCode', async () => {
        const reqBody = {
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode: ' ',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation','correlationId', reqBody, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - missing rider name', async () => {
        const reqBody = {
            riders:[
                {
                    productCode:'ISRDADB24',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty rider name', async () => {
        const reqBody = {
            riders:[
                {
                    name: ' ',
                    productCode: 'ISRDADB24',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - missing coverage', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - coverage too large', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 10000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - negative coverage amount', async () => {
        const reqBody = {
            coverage: 5000,
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: -1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - non-integer coverage amount', async () => {
        const regBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 1000.5,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, {}, app,map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - invalid coverage amount', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 'None',
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation','correlationId', reqBody, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount too low', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 2000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Rider "coverage" amount below minimum'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount too high', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 400000,
                },
            ],
        };
        const quote = {
            riders: [
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Rider "coverage" amount above maximum'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount not in quote', async () => {
        const reqBody = {
            coverage: 15000,
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15500,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 15000,
                        },
                        {
                            coverage: 16000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map,res);
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Rider "coverage" amount not in quote'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider ineligible', async () => {
        const reqBody = {
            coverage: 5000,
            riders: [
                {
                    name: 'Accidental Death Benefit',
                    productCode:'ISRDADB24',
                    coverage: 5000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: false,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyon(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
expect(spyInfoLogger).toHaveBeenCalledwith(expect.stringContaining('Ineligible for rider'), expect.anything());
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider not found in quote', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Extra',
                    productCode: 'EXTRA',
                    coverage: 5000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: false,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 100000,
                    coverageoptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map,res);
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid rider "productCode"'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });
});
