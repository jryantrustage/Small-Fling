import dotenv from 'dotenv';
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { insuranceSegmentRepo } from ', ../../repositories/InsuranceSegmentRepo.js'
import { dlxEncryptionApiclient } from '../../utils/DlxEncryptionApiclient.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { dlxUSPSApiclient } from ' '../../utils/DlxUSPSApiclient.js';
import { insuranceApputils } from '../../utils/InsuranceApputils.js';
import type { RequestContext } from '../../utils/RequestContext.js';

describe('Insurance App Service Test Cases', () => {
    // setup the ENv config
    dotenv.config({ quiet: true });

    beforeEach(() => {
        jest.resetAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('Map Common Request Fields', async () => {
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
        const pType = map.get(dfi.LifeInsuranceProductType)?.value;
        expect(pType).toBe('Term Life');
    });

    test('Map Common Request Fields - empty request', async () => {
        const reqBody = {};
        const coreProduct = {
            type: 'life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const pType = map.get(dfi.LifeInsuranceProductType)?.value;
        expect(pType).toBe('Term Life');
        const billMethod = map.get(dfi.BillingMethod)?.value;
        expect(billMethod).toBe('ACH');
        const billFreq = map.get(dfi.BillingFrequency)?.value;
        expect(billFreq).toBe('Monthly');
    });

    test('verifyRequiredAppFields - minimal', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                date0fBirth: ^1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const age = map.get(dfi.ApplicantAge)?.value;
        expect(age).toBeDefined();
    });

    test('verifyRequiredAppFields - alternate DoB format mm/dd/yyyy', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                date0fBirth:'01/15/1980',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const age = map.get(dfi.ApplicantAge)?.value;
        expect(age).toBeDefined():
    });

    test('verifyRequiredAppFields - DoB fields', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const dob = map.get(dfi.DateofBirth)?.value;
        expect(dob).toBe('1980-01-15');

        const dobDisplay = map.get(dfi.DateofBirthFormatted)?.value;
        expect(dobDisplay).toBe('01/15/1980');
    });

    test('verifyRequiredAppFields - Gender - Male', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'm',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const genderField = map.get(dfi.Gender)?.value;
        expect(genderField).toBe('Male');
    });

    test('verifyRequiredAppFields - Gender - Female', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'f',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const genderField = map.get(dfi.Gender)?.value;
        expect(genderField).toBe('Female');
    });

    test('verifyRequiredAppFields - fail, no product', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            // productCode: "2016 SITERM",
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing or invalid productCode'),
            expect.anything()
        };
    });

    test('verifyRequiredAppFields - fail, invalid CU contract number', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-01',
            },
            creditUnion: {
                contractNumber: '1234',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('invalid contract number'),
            expect.anything()
        };
    });

    test('verifyRequiredAppFields - fail, no state or zip code', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                // state: "WI",
                gender: 'Male',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing state abbreviation or zip code'),
            expect.anything()
    });
    });

    test('verifyRequiredAppFields - fail, invalid state abbr', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WIS',
                gender: 'Male',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('invalid state abbreviation'),
            expect.anything()
        };
    });

    test('verifyRequiredAppFields - fail, invalid zip code', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                postalCode: '1234',
                gender: 'Male',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp, map, res);

        expect(resp).toBeDefined();

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('invalid postal code'), expect.anything());
    });

    test('verifyRequiredAppFields - fail, no value for gender', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: '',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('missing sex at birth'), expect.anything());
    });

    test('verifyRequiredAppFields - fail, invalid gender', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'None',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('unsupported sex at birth'),
            expect.anything()
        };
    });

    test('verifyRequiredAppFields - fail, no DOB', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                // dateOfBirth: "2100-01-01"
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('missing date of birth'), expect.anything());
    });
    test('verifyRequiredAppFields - fail, invalid DOB', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '2100-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('invalid date of birth'),expect.anything());
    });

    test('verifyRequiredAppFields - fail, missing coverage', async () => {
        const spyWarnLogger = jest.spyOn(logger, 'warn');
        const reqBody = {
            productCode: '2016 SITERM',
            // coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Female',
                dateOfBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp,map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing or invalid coverage'),
            expect.anything()
        };
    });

    test('mapCASV1RequestFieldsToApp - minimal', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(dlxEncryptionApiClient, 'encryptSSN').mockResolvedValueOnce('1234');

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp, map, {});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - w/ SSN', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
                socialSecurityNumber: '123456789',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(dlxEncryptionApiClient, 'encryptSSN').mockResolvedValueOnce('1234');

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const eSSN = map.get(dfi.ApplicantSSN)?.value;
        expect(eSSN).toBeDefined();
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 0', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '0',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsV1RequestFieldsToApp('test', reqBody, iApp,map,{);

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('None');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 1', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '1',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 3', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '3',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsV1RequestFieldsToApp('test', reqBody, iApp, map, {});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Quarterly');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 6', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '6',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Semiannual');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 12', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '12',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp, map, {});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Annual');
    });

    test('mapCASV1RequestFieldsToApp - beneficiaries', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            beneficiaries: [
                {
                    relationship: 'Child',
                    firstName: 'Susan',
                    lastName: 'Smith',
                },
                {
                    relationship: 'Friend',
                    firstName: 'Robert',
                    middleName: 'Thomas',
                    lastName: 'Martin',
                    suffix: 'SR',
                },
            ],
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

const resp = await insuranceAppService.mapCAsV1RequestFieldsToApp('test', reqBody, iApp, map, {});

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - Partner Contract Number', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            marketingName: 'Marketing Name',
            operationalName: 'Operational Name',
            legalName: 'Legal Name',
        });

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Marketing Name');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '9',
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            operationalName: 'Operational Name',
            legalName: 'Legal Name',
        });

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Operational Name');
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number, only Legal Name', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValueOnce({
            legalName: 'Legal Name',
        });

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });

test('mapCAsv1RequestFieldsToApp - CU Contract Number and Partner not swapped for Branding',async ()=> {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '12345678',
            },
            creditUnion: {
                contractNumber: '87654321',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            legalName: 'Legal Name',
        });

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });

test('mapCAsv1RequestFieldsToApp - CU Contract Number and Partner are swapped for Branding', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: 'WI',
                gender: 'Male',
                dateOfBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '04814564',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            legalName: 'Legal Name',
        });

const resp = await insuranceAppService.mapCAsv1RequestFieldsToApp('test', reqBody, iApp,map,{});

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });
    test('fetchLocationFromZip - ok', async () => {
        jest.spyOn(dlxUSPSApiClient, 'getCityStates').mockResolvedValueOnce([]);
const cityStates = await insuranceAppService.fetchLocationFromzip('test', '1234', '51730');
        expect(cityStates).toBeDefined();
    });

    test('fetchLocationFromZip - fail', async () => {
        jest.spyOn(dlxUSPSApiClient, 'getCityStates').mockImplementationOnce(() => {
            throw new Error('Request failed');
        });
const cityStates = await insuranceAppService.fetchLocationFromzip('test', '1234', '51600');
        expect(cityStates).toBeUndefined();
    });

    test('getQuoteForApp', async () => {
        const iApp = new InsuranceApplication();
        iApp.productCode = 'a';
        const map = new Map<string, InsuranceAppDataValue>();
        map.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'true'));
map.set(dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1oooo'));
map.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Monthly'));
        map.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '12345678')
        };
map.set(dfi.ApplicantCurrentAddressState, new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState,'wI')):
        map.set(
            dfi.ApplicantCurrentAddressZipCode,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressZipCode, '12345')
        };
        map.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        map.set(dfi.QuoteDOB, new InsuranceAppDataValue(dfi.QuoteDOB, '01/01/1988'));
        map.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'ACH'));

        jest.spyOn(ipaApiClient, 'generateQuote').mockResolvedValueOnce({
            quotes: [
                {
                    productCode: 'a',
                    calculatedIssueAge: '0',
                    isEligible: 'true',
                    coverageOptions: [
                        {
                            billingMethod: 'ACH',
                            billingFrequency: 'Monthly',
                            underwritingClassCode: 'S',
                            coveragePremiums: [
                                {
                                    coverage: '10000',
                                    premium: '10.25',
                                },
                            ],
                        },
                    ],
                    riders: [],
                    billingOptions: [],
                    coverageMap: [],
                    isDollarDeviated: 'false',
                    dollarDeviatedAmount: '0',
                    lineOfBusiness: 'Life',
                    systemProductCode: 'a',
                    perLifeMaxCoverage: '100000',
                },
            ],
        });

        const resp = await insuranceAppService.getQuoteForApp('1234', map, iApp);

        expect(resp).toBeDefined();
    });

    test('setMapValue', async () => {
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.setMapValue(map, '1', undefined);
        insuranceAppService.setMapValue(map, '2', null);
        insuranceAppService.setMapValue(map, '3', '');
        insuranceAppService.setMapValue(map, '4', 'A');
        insuranceAppService.setMapValue(map, '5', true);
        insuranceAppService.setMapValue(map, '6', 'true');
        insuranceAppService.setMapValue(map, '7', 7);
        insuranceAppService.setMapValue(map, '8', '8');
        insuranceAppService.setMapValue(map, '9', [1, 2, 3] as any);
        insuranceAppService.setMapValue(map, '10', { a: 'b' } as any);

        expect(map.get('1')).toBe(undefined);
        expect(map.get('2')).toBe(undefined);
        expect(map.get('3')).toBe(undefined);
        expect(map.get('4')?.fieldCode).toBe('4');
        expect(map.get('4')?.value).toBe('A');
        expect(map.get('5')?.value).toBe('true');
        expect(map.get('6')?.value).toBe('true');
        expect(map.get('7')?.value).toBe('7');
        expect(map.get('8')?.value).toBe('8');
        expect(map.get('9')).toBe(undefined);
        expect(map.get('10')).toBe(undefined);
    });

    test('getPrimaryCoverageOptions - for Standard underwriting class', async () => {
        const coverageOption = {
            coverage: '10000',
            premium: [
                {
                    frequency: 'Monthly',
                    amount: '10.25',
                },
            ],
        };
        const quote = {
            productCode: 'a',
            coverageOptions: [coverageOption],
        };
        const spyInfoLogger = jest.spyOn(logger, 'info');
        const result = insuranceAppService.getPrimaryCoverageOptions(quote, 'Standard', '1234');
        expect(spyInfoLogger).not.toHaveBeenCalledWith(
            expect.stringContaining('Use Matched Underwriting Coverage Option'),
            expect.anything()
        };
// No options matched 'Standard' (no underwritingDescription), so original options arereturned
        expect(result).toEqual([coverageOption]);
    });

    test('getPrimaryCoverageOptions - for Preferred underwriting class', async () => {
        const preferredOption = {
            billingMethod: 'ACH',
            billingFrequency: 'Monthly',
            underwritingClassCode: 'N',
            underwritingDescription: 'Preferred Tobacco',
            coveragePremiums: [{ coverage: '5000', premium: 15.71 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            calculatedIssueAge: 0,
            isEligible: true,
            coverageOptions: [preferredOption],
        };
        const spyInfoLogger = jest.spyOn(logger, 'info');
const result = insuranceAppService.getPrimaryCoverageoptions(quote, 'Preferred Tobacco','1234');
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Use Matched Underwriting Coverage Option'),
            expect.anything()
        };
        // Matched option is returned
        expect(result).toEqual([preferredOption]);
    });

test('getPrimaryCoverageoptions - returns original options when no underwriting descriptionmatches',()=>{
        // Regression: previously an empty array was returned when nothing matched
        const standardOption = {
            billingMethod: 'ACH',
            billingFrequency: 'Monthly',
            underwritingClassCode: 'S',
            underwritingDescription: 'Standard',
            coveragePremiums: [{ coverage: '10000', premium: 25.5 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            coverageOptions: [standardOption],
        };
const result = insuranceAppService.getPrimaryCoverageoptions(quote, 'Preferred Tobacco', '1234');
// 'Standard' does not include 'Preferred Tobacco', so original options must be preserved
        expect(result).toEqual([standardOption]);
    });

test('getPrimaryCoverageoptions - filters to only matching options when multiple optionsexist',()=>{
        const preferredOption = {
            underwritingDescription: 'Preferred Tobacco',
            coveragePremiums: [{ coverage: '5000', premium: 15.71 }],
        };
        const standardOption = {
            underwritingDescription: 'Standard',
            coveragePremiums: [{ coverage: '10000', premium: 25.5 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            coverageOptions: [preferredOption, standardOption],
        };
const result = insuranceAppService.getPrimaryCoverageoptions(quote, 'Preferred Tobacco','1234');
        expect(result).toEqual([preferredOption]);
        expect(result).toHaveLength(1);
    });

    describe('setRiderPremiumsFromQuote - PaymentAmountFreq calculation', () => {
        const buildQuote = (coverageOptions: any[], riders: any[] = []) => ({
            productCode: 'a',
            coverageOptions,
            riders,
        });

        const buildCoverageOption = (
            billingFrequency: string,
            coveragePremiums: { coverage: string; premium: number }[],
            underwritingDescription = 'Standard'
        ) => ({
            billingMethod: 'ACH',
            billingFrequency,
            underwritingClassCode: 'S',
            underwritingDescription,
            coveragePremiums,
        });

        const setupDataFieldsMap = (
            coverage: string,
            frequency: string,
            riderSelections: { selected: string; premium: string }[] = []
        ) => {
            const map = new Map<string, InsuranceAppDataValue>();
            map.set(
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, coverage)
            };
map.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, frequency));
            riderSelections.forEach((rider, i) => {
map.set(dfi.RiderSelected(i), new InsuranceAppDataValue(dfi.RiderSelected(i), rider.selected));
map.set(dfi.RiderPremium(i), new InsuranceAppDataValue(dfi.RiderPremium(i), rider.premium)):
            });
            return map;
        };

        beforeEach(() => {
            jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Standard');
        });

        test('sets PaymentAmountFreq with base premium only when no riders selected', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '1oooo', premium: 25.5 J)J);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$25.50 Monthly');
        });

        test('sets PaymentAmountFreq with base premium + selected rider premiums', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '1oooo', premium: 25.5 J)J);
            const map = setupDataFieldsMap('10000', 'Monthly', [
                { selected: 'true', premium: '$5.00' },
                { selected: 'true', premium: '$3.25' },
            ]];
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$33.75 Monthly');
        });

        test('excludes unselected rider premiums from total', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '1oooo', premium: 20 J));
            const map = setupDataFieldsMap('10000', 'Monthly', [
                { selected: 'true', premium: '$5.00' },
                { selected: 'false', premium: '$10.00' },
            ]];
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$25.00 Monthly');
        });

        test('uses 0 base premium when coverage does not match quote', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '5oooo', premium: 100 J)J);
const map = setupDataFieldsMap('1oooo', 'Monthly', [{ selected: 'true', premium: '$5.00' {j);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$5.00 Monthly');
        });

        test('uses 0 base premium when frequency does not match quote', () => {
const quote = buildQuote([buildCoverageoption('Annual', [{ coverage: '1oooo', premium: 200 J)]);
            const map = setupDataFieldsMap('10000', 'Monthly', [{ selected: 'true', premium: '$7.50' }]);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$7.50 Monthly');
        });

        test('sets PaymentAmountFreq to $0.00 when no match and no riders', () => {
const quote = buildQuote([buildCoverageoption('Annual', [{ coverage: '5oooo', premium: 300 J)]);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$0.00 Monthly');
        });

        test('handles empty coverageOptions gracefully', () => {
            const quote = buildQuote([]);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$0.00 Monthly');
        });

        test('handles undefined coverageOptions gracefully', () => {
            const quote = { productCode: 'a', riders: [] };
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$0.00 Monthly');
        });

        test('uses Quarterly frequency in PaymentAmountFreq label', () => {
            const quote = buildQuote([buildCoverageOption('Quarterly', [{ coverage: '25000', premium: 75 }])]);
            const map = setupDataFieldsMap('25000', 'Quarterly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$75.00 Quarterly');
        });

        test('frequency matching is case-insensitive', () => {
const quote = buildQuote([buildCoverageoption('monthly', [{ coverage: '1oooo', premium: 30 ])]);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$30.00 Monthly');
        });

        test('defaults frequency to Monthly when BillingFrequency not in map', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '1oooo', premium: 15 J));
            const map = new Map<string, InsuranceAppDataValue>();
            map.set(
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')
            };
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$15.00 Monthly');
        });

        test('sums multiple selected riders with base premium correctly', () => {
const quote = buildQuote([buildCoverageoption('Monthly', [{ coverage: '1oooo', premium: 10 J));
            const riderSelections = [
                { selected: 'true', premium: '$2.00' },
                  selected: 'true', premium: '$3.00' },
                { selected: 'false', premium: '$4.00' },
                { selected: 'true', premium: '$1.50' },
            ];
            const map = setupDataFieldsMap('10000', 'Monthly', riderSelections);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.paymentAmountFreq)?.value;
            // base 10 + riders 2+3+1.5 = 16.50
            expect(paymentAmountFreq).toBe('$16.50 Monthly');
        });

test('keeps BillingAmount as base premium and uses rider premium for the underwriting class',()=>{
            const quote = buildQuote(
                [buildCoverageOption('Quarterly', [{ coverage: '10000', premium: 30 }])],
                [
                    {
                        name: 'ISRDADB24',
                        isEligible: true,
                        coverageOptions: [
                            buildCoverageOption('Quarterly', [{ coverage: '15000', premium: 9 }], 'Preferred'),
buildCoverage0ption('Quarterly', [{ coverage: '15ooo', premium: 6}],'Standard'),
                        ],
                    },
                ]
            };
const map = setupDataFieldsMap('1oooo', 'Quarterly', [{ selected: 'true', premium: '$2.00' {]);
map.set(dfi.RiderProductCode(O), new InsuranceAppDataValue(dfi.RiderProductCode(o), 'ISRDADB24'));
map.set(dfi.RiderCoverage(O), new InsuranceAppDataValue(dfi.RiderCoverage(O), 15000'));
            // combined amount saved from the payment frequency dropdown
            map.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, '$32.00'));

insuranceAppService.setRiderPremiumsFromQuote(map, new InsuranceApplication(), quote, '1234');

            expect(map.get(dfi.RiderPremium(0))?.value).toBe('$6.00');
            expect(map.get(dfi.BillingAmount)?.value).toBe('$30.00');
            expect(map.get(dfi.PaymentAmountFreq)?.value).toBe('$36.00 Quarterly');
        });
    });

    // ---------------------------------------------------------------
    // clearSegmentsAfterAuthSection
    // ---------------------------------------------------------------

    describe('clearSegmentsAfterAuthSection', () => {
        const corrId = 'test-corr-id';

        const mockRequestContext = (): RequestContext =>
            {{
                corrId,
                schema: 'T1234',
                tenantId: 'tenant-id',
                contractNumber: 'CONTRACT',
                jwt: 'mock-jwt',
                insuranceApp: {} as InsuranceApplication,
                originalDataFields: new Map(),
            }) as RequestContext;

        const makeSegment = (
            segmentCode: string,
            sectionNumber: number,
            segmentNumber: number,
            overrides: Partial<InsuranceSegment> = {}
        ): InsuranceSegment => {
            const seg = new InsuranceSegment();
            seg.segmentCode = segmentCode;
            seg.sectionNumber = sectionNumber;
            seg.segmentNumber = segmentNumber;
            seg.completed = true;
            seg.visited = true;
            seg.segmentJSON = JSON.stringify({ isComplete: true, visited: true });
            seg.segmentJsonObj = { isComplete: true, visited: true } as any;
            return Object.assign(seg, overrides);
        };

        const makeInsuranceApp = (): InsuranceApplication => {
            const app = new InsuranceApplication();
            app.insuranceAppId = 'app-id-1234';
            return app;
        };

        beforeEach(() => {
jest.spyOn(insuranceSegmentRepo,'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        });

        test('returns early and logs when no auth segment is found', async () => {
            const spyInfo = jest.spyOn(logger, 'info');
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1)];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp(),
                segments,
                corrId
            };

            expect(spyUpdate).not.toHaveBeenCalled();
expect(spyInfo).toHaveBeenCalledwith(expect.stringContaining('No auth segment found'), expect.anything());
        });

        test('returns early and logs when no segments exist after the auth segment', async () => {
            const spyInfo = jest.spyOn(logger, 'info');
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp(),
                segments,
                corrId
            };

            expect(spyUpdate).not.toHaveBeenCalled();
            expect(spyInfo).toHaveBeenCalledWith(
                expect.stringContaining('No segments after auth section to clear'),
                expect.anything()
            };
        });

test('clears segments after SEGMENT-AUTHORIZATION and calls updateInsuranceSegmentsAsync', async () => {
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment, postAuthSegmentl;

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp(),
                segments,
                corrId
            };

            expect(spyUpdate).toHaveBeenCalledWith(corrId, 'T1234', [postAuthSegment]);
            expect(postAuthSegment.completed).toBe(false);
            expect(postAuthSegment.visited).toBe(false);
            expect(postAuthSegment.segmentJsonObj?.isComplete).toBe(false);
            expect(postAuthSegment.segmentJsonObj?.visited).toBe(false);
        });

test('clears segments after SEGMENT-VOICE-SIGNATURE and calls updateInsuranceSegmentsAsync', async () => {
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const voiceSigSegment = makeSegment('SEGMENT-VOICE-SIGNATURE', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-HEALTH-QUESTIONS', 2, 2);
            const laterSectionSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [
                makeSegment('SEGMENT-PERSONAL-INFO', 1, 1),
                voiceSigSegment,
                postAuthSegment,
                laterSectionSegment,
            ];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp(),
                segments,
                corrId
            };

expect(spyUpdate).toHaveBeenCalledwith(corrId, 'T1234', [postAuthSegment, laterSectionSegment]);
            expect(postAuthSegment.completed).toBe(false);
            expect(laterSectionSegment.completed).toBe(false);
        });

test('patches in-memory progress items for sections after the auth section', async ()
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment, postAuthSegmentl;

            const app = makeInsuranceApp();
            app.Progress = {
                progressItemList: [
                    {
                        sectionNumber: 1,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                    {
                        sectionNumber: 2,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                    {
                        sectionNumber: 3,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                ],
            } as any;
            app.progressJSON = JSON.stringify(app.Progress);

await insuranceAppService.clearSegmentsAfterAuthSection(mockRequestContext(), app, segments, corrId);

            // Section 2 is the auth section — should NOT be cleared
            expect(app.Progress?.progressItemList[1].isComplete).toBe(true);
            // Section 3 is after the auth section — should be cleared
            expect(app.Progress?.progressItemList[2].isComplete).toBe(false);
            expect(app.Progress?.progressItemList[2].progressSegmentsComplete).toBe(0);
            expect(app.Progress?.progressItemList[2].segments[0].isComplete).toBe(false);
        });

        test('catches and swallows repo errors without rethrowing', async () => {
jest.spyOn(insuranceSegmentRepo,'updateInsuranceSegmentsAsync').mockRejectedValueOnce(
                new Error('DB failure')
            };
            const spyException = jest.spyOn(logger, 'exception');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [authSegment, postAuthSegment];

            await expect(
                insuranceAppService.clearSegmentsAfterAuthSection(
                    mockRequestContext(),
                    makeInsuranceApp(),
                    segments,
                    corrId
                }
            ).resolves.toBeUndefined();

            expect(spyException).toHaveBeenCalledWith(
                expect.stringContaining('Failed to clear segments after auth section'),
                expect.any(Error),
                expect.anything()
            };
        });
    });
});
