import { logger } from 'cmfg-dlx-common';
import { ipaApiclient } from '../InsuranceProviderAdapterApiclient.js';
import microserviceFetch from '../MicroserviceFetch.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { dlxEncryptionApiclient } from '../DlxEncryptionApiclient.js';
import { appResultCode } from '../../models/AppResult.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';

describe('InsuranceProviderAdapterApiclient Update Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('updateBeneficiaries - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'Child')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, '7-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries Response'),
            expect.anything()
        };
    });

    test('updateBeneficiaries - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
             'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'Child')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-1', 'Child')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-FIRST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-1', 'Nancy')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-1', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-2', 'Child')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-2', 'Robert')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-2' 'Smith')
        };

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, '7-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        };
    });

    test('updateBeneficiaries - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'Child')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, '7-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        };
    });

    test('updateBeneficiaries - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'Child')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, '7-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        };
    });

test('updateBeneficiaries - splits allocation equally among primaries and contingents(DTC)', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Two primaries, one contingent
dataValues.set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O','PERSON'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O','Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Alice')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'Child')
        };

dataValues.Set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1','PERSON'));
        dataValues.set(
             'FIELD-BENEFICIARY-DESIGNATION-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-1', 'Bob')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-1', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-1', 'Child')
        };

dataValues.Set('FIELD-BENEFICIARY-TYPE-2', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2','PERSON'));
        dataValues.set(
             'FIELD-BENEFICIARY-DESIGNATION-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-2', 'Charlie')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-2', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-2', 'Child')
        };

        const respJsON = {
            result: { code: O, errors: [] },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, '7-alloc', {);

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries Response'),
            expect.anything()
        };
    });

test('updateBeneficiaries - splits allocation among primaries and contingents with mixedbeneficiary types AA', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Primary PERSON
dataValues.set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O','PERSON'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O','Alice')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O','Child')
        };

        // Primary TRUST
dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1','TRUST'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-TRUST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TRUST-NAME-1', 'Smith Family Trust')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1', 'Trust')
        };

        // Contingent ORGANIZATION
        dataValues.set(
            'FIELD-BENEFICIARY-TYPE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2', 'ORGANIZATION')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-NAME-2', 'Charity Org')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-2',
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-2',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-2', '123 Main St')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-2'
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-2', 'Suite 100')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-2',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-2', 'Metropolis')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-2', 'NY')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-2',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-2', +10001')
        };

        // Contingent ESTATE
dataValues.Set('FIELD-BENEFICIARY-TYPE-3', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-3','ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-3', 'Contingent')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-3', 'Estate')
        };

        const respJsON = {
            result: { code: O, errors: [] },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, 'alloc-mixed-types', {});

        const reqBody = JSON.parse(putSpy.mock.calls[o][2]);
        const primaries = reqBody.beneficiaries.filter((b: any) => b.designation === 'Primary');
const contingents = reqBody.beneficiaries.filter((b: any) => b.designation ==='Contingent');

        // There are 2 primaries, so each should get 50%
        expect(primaries.length).toBe(2);
        expect(primaries[o].allocationPercentage).toBe(50);
        expect(primaries[1].allocationPercentage).toBe(50);

        // There are 2 contingents, so each should get 50%
        expect(contingents.length).toBe(2);
        expect(contingents[0].allocationPercentage).toBe(50);
        expect(contingents[1].allocationPercentage).toBe(50);

        // Spot check types
        expect(primaries.map((b) => b.type).sort()).toEqual(['PERSON', 'TRUSsT']);
        expect(contingents.map((b) => b.type).sort()).toEqual(['ESTATE', 'ORGANIZATION']);
    });

    test('updateBeneficiaries - maps all beneficiary types correctly', async () => {
        // const spyInfoLogger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Person
dataValues.set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O','PERSON'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Alice')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O', 'Child')
        };

        // Trust
dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1','TRUST'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-TRUST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TRUST-NAME-1', 'Smith Family Trust')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1', 'Trust')
        };

        // Estate
dataValues.Set('FIELD-BENEFICIARY-TYPE-2', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2','ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-2', 'Estate')
        };

        // Organization
        dataValues.set(
             'FIELD-BENEFICIARY-TYPE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-3', 'ORGANIZATION')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-DESIGNATION-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-3', 'Contingent')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-NAME-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-NAME-3', 'Charity Org')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-3',
new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-3', 'Charity')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-3',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-3', '123 Main St')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-3'
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-3',
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-3',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-3', 'Metropolis')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-3'
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-3', 'NY')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-3',
new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-3', +10001')
        };

        const respJSON = {
            result: { code: O, errors: [] },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, 'beneficiary-types', {});

        // Check the request body sent to the API
        const reqBody = JSON.parse(putSpy.mock.calls[o][2]);
        expect(reqBody.beneficiaries.length).toBe(4);

        // Person
        expect(reqBody.beneficiaries[o]).toMatchobject({
            name: expect.objectContaining({ firstName: 'Alice', lastName: 'Smith' }),
            relationship: 'Child',
            type: 'PERSON',
            designation: 'Primary',
        });

        // Trust
        expect(reqBody.beneficiaries[1]).toMatchobject({
            orgName: 'Smith Family Trust',
            relationship: 'Trust',
            type: 'TRUST',
            designation: 'Primary',
        });

        // Estate (should NoT have name/orgName)
        expect(reqBody.beneficiaries[2]).toMatchobject({
            relationship: 'Estate',
            type: 'ESTATE',
            designation: 'Contingent',
        });
        expect(reqBody.beneficiaries[2].orgName).toBeUndefined();

        // Organization
        expect(reqBody.beneficiaries[3]).toMatchobject({
            orgName: 'Charity Org',
            relationship: 'Charity',
            type: 'ORGANIZATION',
            designation: 'Contingent',
            address: expect.objectContaining({
                address1: '123 Main St',
                address2: 'Suite 100',
                city: 'Metropolis',
                stateAbbr: 'NY',
                zipCode: '10001',
            }],
        });
    });

    test('updateBeneficiaries - estate beneficiary does not send name/orgName', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

dataValues.set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0','ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        };

        const respJsoN = {
            result: { code: o, errors: [] }.
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, 'estate-no-name', {});

        const reqBody = JSON.parse(putSpy.mock.calls[o][2]);
        expect(reqBody.beneficiaries[o].type).toBe('ESTATE'):
        expect(regBody.beneficiaries[o].orgName).toBeUndefined():
        expect(reqBody.beneficiaries[o].name).toBeUndefined();
    });

    test('updateBeneficiaries - more than one estate beneficiary provided', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const spywarnlogger = jest.spyon(logger, 'warn');
        const dataValues = new Map<string, InsuranceAppDataValue>();

dataValues.Set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O','ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O', 'Primary')
        };
        dataValues.set(
             'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        };

        dataValues.Set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-1' 'Estate')
        };

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message:
'MoreThanoneEstate:Only one Estate can be named across primary and contingent allocations',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, 'two-estates', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries with more than one estate'),
            expect.anything()
        };
        expect(putSpy).toHaveBeenCalledTimes(0);
    });

test('updateBeneficiaries - more one estate beneficiary provided but Cas thought otherwise', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const spywarnlogger = jest.spyon(logger, 'warn');
        const dataValues = new Map<string, InsuranceAppDataValue>();

dataValues.set('FIELD-BENEFICIARY-TYPE-O', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0','ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-O', 'Primary')
        };
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        };

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message:
'MoreThanoneEstate:Only one Estate can be named across primary and contingent allocations',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJsoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateBeneficiaries(iApp, dataValues, 'two-estates-from-result', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Beneficiaries with more than one estate'),
            expect.anything()
        };
        expect(putSpy).toHaveBeenCalledTimes(1);
    });

    test('updateUnderwriting - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HEALTH-QUESTION-O-OPTIONS-ALL',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-0-OPTIONS-ALL', 'QC1,QC2')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-O-OPTIONS',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-0-OPTIONS', 'QC1')
        };
dataValues.Set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3',"Yes'));
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobacCO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-height',
new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-height', "{"feet":"5","inches":"10"}')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Weight',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-weight', '200')
        };
        dataValues.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-2', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Underwriting Response'),
            expect.anything()
        };
    });

test('updateUnderwriting - uses questionId as questionCode when using raw health questions', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-QC3',
                                    questionId:'Q_Med_CustomQuestion',
                                 },
                             ],
                        },
                    ],
                },
            },
          as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIwLALB')
        };
        dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-2a', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'Q_Med_CustomQuestion',
                    answer: 'Yes',
                },
            ]]
        };
    });

test('updateUnderwriting - uses questionId over fieldLabel when fieldLabel has been replaced with question text (regression for HealthQuestionsRawHandler overwrite)', async () =>
        // Simulates the production state after HealthQuestionsRawHandler runs:
        // - df.questionId is set to the original raw ID (e.g. 'Q_Med_Tobacco')
        // - df.fieldLabel is REPLACED with the human-readable question text
        // The fix ensures questionId takes priority so FIELD-HQA-Q_Med_Tobacco is used,
// not FIELD-HQA-Have you used tobacco... which VoiceSignatureEndingHandler cannot match.
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSoN = JSON.stringify([
            { questionId: 'Q_Med_Tobacco' },
             { questionId: 'Q_Med_Hospitalized' ,
        ]];
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                     fieldCode: 'FIELD-HEALTH-QUESTION-MED-TOBACCO',
                                     // questionId preserved by HealthQuestionsRawHandler
                                    questionId: 'Q_Med_Tobacco',
// fieldLabel replaced with human-readable text by HealthQuestionsRawHandler
fieldLabel: 'Have you used tobacco or nicotine products within the past 12 months?',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-MED-HOSPITALIZED',
                                    questionId:'Q_Med_Hospitalized',
fieldLabel: 'Are you currently confined in a hospital or nursing facility?',
                                 },
                             ],
                        },
                    ],
                },
            },
          as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIwLALB')
        };
        dataValues.set(
             'FIELD-HEALTH-QUESTION-MED-TOBACCO',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-TOBACCO', 'true')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-MED-HOSPITALIZED',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-HOSPITALIZED', 'false')
        };

        const respJsoN = { result: { code: o, errors: [] }, payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN } as Response;
        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-regression-fieldlabel', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        // Should use Q_Med_Tobacco (from questionId), NoT the full question text as the code
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                { questionCode: 'Q_Med_Tobacco', answer: 'Yes' ,
                  questionCode: 'Q_Med_Hospitalized', answer: 'No' },
            ]]
        };
        // Verify the long question text was NoT used as a question code
        const questionCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);
expect(questionCodes).not.toContain('Have you used tobacco or nicotine products withinthe past 12 months?');
expect(questionCodes).not.toContain('Are you currently confined in a hospital or nursing facility?');
    });

test('updateUnderwriting - non-raw products do not use full fieldLabel text as questionCode', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Retirement',
                                    fieldLabel:
'Are you unable to work or perform normal activities due to a chronic illness or permanent injury?',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Medical',
                                    fieldLabel:
                                         'Have you, within the past 5 years, been treated for or
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Tobacco_User',
                                    fieldLabel:
'Have you used any form of tobacco, including nicotine substitutes, in the last 12 months?',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Driving_History',
                                     fieldLabel:
'Have you within the past 5 years had your license suspended or revoked, or been convicted of driving under the influence?',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Felony_History',
                                    fieldLabel: 'Have you ever been convicted of a felony?',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-height',
                                    fieldLabel: 'Height',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Weight',
                                    fieldLabel: 'Weight',
                                 },
                             ],
                        },
                    ],
                },
            },
          as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 GA whole Life')
        };
dataValues.set(dfi.UsesRawHealthQuestions, new InsuranceAppDataValue(dfi.UsesRawHealthQuestions, 'false'));
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Retirement',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Retirement', 'false')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Medical',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Medical' 'false')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Medical-OPTIONS',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Medical-OPTIONS', '')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Medical-OPTIONS-ALL',
            new InsuranceAppDataValue(
                'FIELD-HEALTH-QUESTION-Medical-OPTIONS-ALL',
'MedicalChk_HIVAIDS,MedicalChk_Cancer,MedicalChk_HeartDisease,MedicalChk_Diabetes,MedicalChk_Stroke,MedicalChk_ChronicDisorder,MedicalChk_AlcoholDrug,MedicalChk_ChronicLiver,MedicalChk_ChronicKidney,MedicalChk_ChronicDepression,MedicalChk_MentalDisorder,MedicalChk_ChronicLung'
            }
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'false')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Driving_History',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Driving_History', 'false')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Felony_History',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Felony_History', 'false')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-height',
new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-height', "{"feet":"5","inches":"11"}')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Weight',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-weight', '166')
        };
        dataValues.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false'));

        const respjsoN = { result: { code: o, errors: [] , payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN  as Response;
        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-regression-nonraw-fieldlabel',{);

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        const questionCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);

        expect(questionCodes).toContain('MedicalChk_HIVAIDs');
        expect(questionCodes).toContain('MedicalChk_Cancer');
        expect(questionCodes).toContain('Retirement'):
        expect(questionCodes).toContain('Medical');
        expect(questionCodes).toContain('Tobacco_User');
        expect(questionCodes).toContain('Driving_History');
        expect(questionCodes).toContain('Felony_History');
        expect(questionCodes).toContain('feet');
        expect(questionCodes).toContain('inches');
        expect(questionCodes).toContain('weight');

        expect(questionCodes).not.toContain(
'Are you unable to work or perform normal activities due to a chronic illness or permanent injury?'
        };
        expect(questionCodes).not.toContain(
'Have you, within the past 5 years, been treated for or diagnosed by a medical professional with the following:'
        };
        expect(questionCodes).not.toContain(
'Have you used any form of tobacco, including nicotine substitutes, in the last 12 months?'
        );
    });

test('updateUnderwriting - handles uppercase HEIGHT and wEIGHT question codes', async (() =>
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                     fieldCode: 'FIELD-HEALTH-QUESTION-HEIGHT',
                                    questionId: 'HEIGHT',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-WEIGHT',
                                    questionId: 'WEIGHT',
                                 },
                             ],
                        },
                    ],
                },
            },
          as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIwLALB')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-HEIGHT',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-HEIGHT',
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-WEIGHT',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-WEIGHT', '210')
        };

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-2b', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'feet',
                    answer: '6',
                },
                {
                    questionCode: 'inches',
                    answer: '1',
                },
                {
                    questionCode: 'weight',
                    answer: '210',
                },
            ]]
        };
    });

    test('updateUnderwriting - dedupes duplicate raw and mapped question codes before CAs
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSoN = JSON.stringify([{ questionId: 'Q_Med_Tobacco' ]);
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-MED-TOBACCO',
                                    questionId: 'Q_Med_Tobacco',
                                 },
                             ],
                        },
                    ],
                },
            },
         J as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIwLALB')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-MED-TOBACCO',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-TOBACCO', 'true')
        };
        // Simulate stale raw HQA key from prior render + new mapped questionId key.
dataValues.set('FIELD-HQA-MED-TOBACCO', new InsuranceAppDataValue('FIELD-HQA-MED-TOBACCO','true'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-dedupe', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        const qCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);
        expect(qCodes.filter((code: string) => code === 'Q_Med_Tobacco')).toHaveLength(1):
    });

test('updateUnderwriting - skips label codes and non-whitelisted raw question codes', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSoN = JSON.stringify([
            {
                questionId: 'Q_Med_CustomQuestion',
            },
        ]];
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-QC3',
                                    questionId: 'Q_Med_CustomQuestion',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-LabelOnly',
                                    questionId: 'Label_Med_Only',
                                 },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-HiddenQuestion',
                                    questionId:'Q_Med_NotInwhitelist',
                                 },
                             ],
                        },
                    ],
                },
            },
         J as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIwLALB')
        };
dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3','true'));
        dataValues.set(
             'FIELD-HEALTH-QUESTION-LabelOnly',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-LabelOnly', 'true')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-HiddenQuestion',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-HiddenQuestion', 'true')
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-2c', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody.healthQuestionAnswers).toEqual([
            {
                questionCode: 'Q_Med_CustomQuestion',
                answer: 'Yes',
            },
        ]];
    });

test('updateUnderwriting - does not use questionId as questionCode when not using raw health questions', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonobj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-QC3',
                                 },
                             ],
                        },
                    ],
                },
            },
        J as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')
        };
dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3','true'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-2b', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'Qc3',
                    answer: 'Yes',
                },
            ]]
        };
    });

    test('updateUnderwriting - locked', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'true'));

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Health Questions already submitted'),
            expect.anything()
        };
    });

test('updateUnderwriting - skips CAs update when underwriting status is not Incomplete',async ()=> {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-locked-underwriting';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Pending')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        };

        const putspy = jest.spyon(microserviceFetch, 'put');

const result = await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-underwriting-lock',{);

        expect(result.appResultCode).toBe(appResultCode.RC_sUCCESS);
        expect(result.updateQuote).toBe(false);
        expect(putSpy).not.toHaveBeenCalled();
        expect(dataValues.get(dfi.HealthQuestionsLocked)?.value).toBe('true');
    });

test('updateUnderwriting - skips CAs update when app underwriting status is not Incompleteand field is missing', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-locked-underwriting-fallback';
        iApp.externalUnderwritingstatus = 'Approved';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        };

        const putSpy = jest.spyon(microserviceFetch, 'put');

const result = await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-underwriting-lock-fallback', {});

        expect(result.appResultCode).toBe(appResultCode.RC_sUCCEss);
        expect(result.updateQuote).toBe(false);
        expect(putSpy).not.toHaveBeenCalled();
        expect(dataValues.get(dfi.HealthQuestionsLocked)?.value).toBe('true');
    });

test('updateUnderwriting - submits CAs update when underwriting status is Incomplete',async ()=> {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceAppUnderwritingstatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingstatus, 'Incomplete')
        };
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

const result = await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-underwriting-incomplete',{});

        expect(result.appResultCode).toBe(appResultCode.RC_SUCCESS);
        expect(putSpy).toHaveBeenCalledTimes(1);
    });

    test('updateUnderwriting - Life Systems Timeout', async () =>
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        };
        dataValues.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false'));

        const respJsoN = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        };
    });

    test('updateUnderwriting - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobacCO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUEsTION-Tobacco_User', 'Yes')
        };
        dataValues.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        };
    });

    test('updateUnderwriting - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HEALTH-QUESTION-TobaccO_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        };
        dataValues.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false'));

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateUnderwriting(iApp, dataValues, '8-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Insured Response'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - locked', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.IdentityInfoLocked, new InsuranceAppDataValue(dfi.IdentityInfoLocked, 'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressZipCode,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressZipCode, '51735-1234')
        };
dataValues.set(dfi.ApplicantPhoneCell, new InsuranceAppDataValue(dfi.ApplicantPhoneCell,'5558675309'));
dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, 'none@nomail.org'));

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Insured Response'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - invalid email address', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
dataValues.Set('FIELD-EMAIL-ADDRESS', new InsuranceAppDataValue('FIELD-EMAIL-ADDRESS',"bob@email'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
             'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_EMAIL);
    });

    test('updateInsuredInfo - invalid applicant address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
dataValues.Set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', 'Main St.'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_FIRST_LINE);
    });

    test('updateInsuredInfo - invalid characters in applicant address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
dataValues.Set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123*Main St.'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsoN = {
            result: {
                code: O,
                errors: [].
            },
            payload: {,
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in applicant address line 2', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.collectCitizenship, new
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
dataValues.set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123 Main St.')):
dataValues.Set('FIELD-MAIL-ADDR-LINE2', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE2','12 & Smith'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
         as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-4', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in applicant phone number', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
dataValues.Set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123 Main St.'));
dataValues.Set('FIELD-HOME-PHONE', new InsuranceAppDataValue('FIELD-HOME-PHONE', '555|86715309'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-5', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - invalid secondary addressee address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123')
        };
        dataValues.set(
             'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, '9-2', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_FIRST_LINE);
    });

test('updateInsuredInfo - invalid characters in secondary addressee address line 1', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123* Main st.')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

test('updateInsuredInfo - invalid characters in secondary addressee address line 2', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.collectCitizenship, new
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123 Main st.')
        };
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2', '4 & 5')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
             'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
             'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-4', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

test('updateInsuredInfo - invalid characters in secondary addressee phone number', async ()
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
             'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123 Main st.')
        };
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-PHONE',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-PHONE', '555|867|5309')
        };
        dataValues.set(
             'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0' '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','true'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
         } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, '9-4', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - invalid zip code', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message: 'zip code does not match state.',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('Invalid Zip Code'),expect.anything());
        expect(errorCode).toEqual(appResultCode.RC_ZIP_MISMATCH);
    });

    test('updateInsuredInfo - unknown Replacement Carrier Name', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message: 'unknownreplacementcarriername policies[oj',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Unknown Replacement Carrier Name'),
            expect.anything()
        };
        expect(errorCode).toEqual(appResultCode.RC_BAD_CARRIER);
    });

    test('updateInsuredInfo - invalid characters in address', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message: 'InvalidCharacters:insured.Address',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {);
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Address Line can only include'),
            expect.anything()
        };
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in secondary addressee address', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message: 'InvalidCharacters:secondaryAddressee',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Address Line can only include'),
            expect.anything()
        };
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - Repeating Characters in phone number', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'INVALID_REQUEST_DATA',
                        message: 'RepeatingCharacters:phone number',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});
        const errorCode = result?.appResult?.inputFieldErrors?.[o]?.code;
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('digits in phone number cannot be the same'),
            expect.anything()
        };
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
        dataValues.set(dfi.ApplicantCitizenship, new
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('wARN - Life App Update Insured - Error'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK' 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-4', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('wARN - Life App Update Insured - Error'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - wyoming Success', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spyDebugLogger = jest.spyon(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wY')
        };
dataValues.set(dfi.ExistingCoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingCoverageSurrenderCharge(o), 'true')
        };
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value":"12",
                "Surrender_Charge_Dollar_Amount": true,
                "Surrender_Charge_Dollar_Amount_Value": "$89.00"
            }

            }
        };

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-6', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('INFo - state is wyoming'),
            expect.anything()
        };

        expect(spyDebugLogger).not.toHaveBeenCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - wyoming Success But No Surrender Charge Check', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spyDebugLogger = jest.spyon(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wY')
        };
dataValues.set(dfi.ExistingCoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingCoverageSurrenderCharge(O), 'unknown')
        };
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(o),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value":"12",
                "Surrender_Charge_Dollar_Amount": true,
                "Surrender_Charge_Dollar_Amount_Value":"$89.00"
            }

            }
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-6', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('INFo - state is wyoming'),
            expect.anything()
        };

        expect(spyDebugLogger).not.toHaveBeenCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - wyoming Failure No Amount', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spyDebugLogger = jest.spyon(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wY')
        };
dataValues.set(dfi.ExistingCoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingCoverageSurrenderCharge(o), 'true')
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-6', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('INFo - state is wyoming'),
            expect.anything()
        };

        expect(spyDebugLogger).toHaveBeenCalledwith(
            expect.stringContaining('DEBUG - wyoming input errors'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - wyoming Failure No Percentage Value', async () => {
        const spyInfoLogger = jest.spyon(logger, 'info');
        const spyDebugLogger = jest.spyon(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship,'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wy')
        };
dataValues.set(dfi.ExistingCoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(o),
            new InsuranceAppDataValue(dfi.ExistingCoverageSurrenderCharge(o), 'true')
        };
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Dollar_Amount": true,
                "Surrender_Charge_Dollar_Amount_Value": "$89.00"
            }

            }
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-6', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('INFo - state is wyoming'),
            expect.anything()
        };

        expect(spyDebugLogger).toHaveBeenCalledwith(
            expect.stringContaining('DEBUG - wyoming input errors'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - wyoming Failure No Dollar Amount Value', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spyDebugLogger = jest.spyon(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wY')
        };
dataValues.set(dfi.ExistingCoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingCoverageSurrenderCharge(o), 'true')
        };
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value":"12",
                "Surrender_Charge_Dollar_Amount": true
            }

            }
        };

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-6', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('INFo - state is wyoming'),
            expect.anything()
        };

        expect(spyDebugLogger).toHaveBeenCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        };
    });

    test('updateInsuredInfo - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.CollectCitizenship, new InsuranceAppDataValue(dfi.CollectCitizenship, 'true'));
dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDataValue(dfi.ApplicantCitizenship, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK' 'true')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        };
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-5', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('wARN - Life App Update Insured - Error'),
            expect.anything()
        };
    });

    test('updatePermissions - ok', async () => {
        const spyInfoLogger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));
dataValues.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'true'));

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues,'10-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Permissions Response'),
            expect.anything()
        };
    });

    test('updatePermissions - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));
dataValues.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'true'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res):

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Permissions - Error'),
            expect.anything()
        };
    });

    test('updatePermissions - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.prescriptionPermission, new
dataValues.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'true'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-2', {);

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Permissions - Error'),
            expect.anything()
        };
    });

    test('updatePermissions - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));
dataValues.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'true'));

        const respJSON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);
        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Permissions - Error'),
            expect.anything()
        };
    });

    test('updatePermissions - sends documents with adboDisclosureConsent true', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spyPut = jest.spyon(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.AdboDisclosureConsent, new InsuranceAppDataValue(dfi.AdboDisclosureConsent, 'true'));

        const respjsoN = { result: { code: o, errors: [] , payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN  as Response;
        spyPut.mockResolvedValueOnce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-adbo-yes', {});

        const putBody = JSON.parse(spyPut.mock.calls[o][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Permissions Response'),
            expect.anything()
        };
    });

test('updatePermissions - sends documents with adboDisclosureConsent false and no timestamp', async () => {
        const spyPut = jest.spyon(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.AdboDisclosureConsent, new InsuranceAppDataValue(dfi.AdboDisclosureConsent, 'false'));

        const respJsoN = { result: { code: O, errors: [] }, payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN } as Response;
        spyPut.mockResolvedValueOnce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-adbo-no', {);

        const putBody = JSON.parse(spyPut.mock.calls[o][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeUndefined();
    });

    test('updatePermissions - sends documents with paDisclosureConsent true', async () => {
        const spyPut = jest.spyon(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaDisclosureConsent, new InsuranceAppDataValue(dfi.PaDisclosureConsent, 'true'));

        const respjsoN = { result: { code: o, errors: [] , payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN } as Response;
        spyPut.mockResolvedValueOnce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-pa-yes', {r);

        const putBody = JSON.parse(spyPut.mock.calls[o][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
    });

test('updatePermissions - sends documents with meBuyersGuideDisclosureConsent true', async
        const spyPut = jest.spyon(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.MeBuyersGuideDisclosureConsent,
            new InsuranceAppDataValue(dfi.MeBuyersGuideDisclosureConsent, 'true')
        };

        const respjsoN = { result: { code: o, errors: [] , payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN } as Response;
        spyPut.mockResolvedValueOnce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-me-yes', {);

        const putBody = JSON.parse(spyPut.mock.calls[o][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
    });

    test('updatePermissions - omits documents when no consent fields present', async () => {
        const spyPut = jest.spyon(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));

        const respjsoN = { result: { code: o, errors: [] , payload: {} } as any;
        const res = { ok: true, status: 200, json: () => respJsoN  as Response;
        spyPut.mockResolvedValueOnce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-no-consent', {});

        const putBody = JSON.parse(spyPut.mock.calls[o][2] as string);
        expect(putBody.documents).toBeUndefined();
    });

    test('updatePermissions - HTTP 500 returns system failure', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        iApp.externalUnderwritingstatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockResolvedValue({ result: { code: -2, errors: [] } }),
        } as unknown as Response;
        const spyPut = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(response);

const result = await ipaApiclient.updatePermissions(iApp, dataValues, '10-system-error',{});

        expect(spyPut).toHaveBeenCalledTimes(1);
        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
    });

    test('updateTermsAndConditions - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-1', {);

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Terms & Conditions Response'),
            expect.anything()
        };
    });

    test('updateTermsAndConditions - HTTP 500 returns system failure', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockResolvedValue({ result: { code: -2, errors: [] } }),
        as unknown as Response;
        const spyPut = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(response);

const result = await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-1-system-error', {});

        expect(spyPut).toHaveBeenCalledTimes(1);
        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
expect(result.appResult?.bannerTitle).toBe('Welu2o19re unable to complete your request.');
        expect(result.appResult?.bannerMessage).toBe(
'Select Save & Continue to try again. If the problem continues, save and close the application, then try again later.'
        };
    });

test('updateTermsAndConditions - unreadable HTTp 500 response returns system failure',async ()=> {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockRejectedValue(new SyntaxError('Unexpected end of JSON input')),
        } as unknown as Response;
        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(response);

const result = await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-1-empty-error', {});

        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
    });

    test('updateTermsAndConditions - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);
        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-2', {);

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Terms & Conditions - Error'),
            expect.anything()
        };
    });

    test('updateTermsAndConditions - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        f as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res):

        await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-2', {);

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Terms & Conditions - Error'),
            expect.anything()
        };
    });

    test('updateTermsAndConditions - Life Systems Error', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234':
        iApp.externalAppstatus = 'InProgress';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

const result = await ipaApiclient.updateTermsAndConditions(iApp, dataValues, '11-2', {;

        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
expect(result.appResult?.bannerTitle).toBe('Welu2o19re unable to complete your request.');
    });

    test('updateCoverage - ok', async () => {
        const spyInfoLogger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1oooo')
        };
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateCoverage(iApp, dataValues, '12-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Coverage Response'),
            expect.anything()
        };
    });

    test('updateCoverage - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1oooo')
        };
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateCoverage(iApp, dataValues, '12-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        };
    });

    test('updateCoverage - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1oooo')
        };
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateCoverage(iApp, dataValues, '12-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        };
    });

    test('updateCoverage - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1oooo')
        };
dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJSON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateCoverage(iApp, dataValues, '12-4', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        };
    });

    test('updateApplicantSignedTimestamp - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateApplicantSignedTimestamp(iApp, dataValues, '13-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Applicant Signed Response'),
            expect.anything()
        };
    });

    test('updateApplicantSignedTimestamp - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, dataValues, '13-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Applicant Signed - Error'),
            expect.anything()
        };
    });

    test('updateApplicantSignedTimestamp - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateApplicantSignedTimestamp(iApp, dataValues, '13-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Applicant Signed - Error'),
            expect.anything()
        };
    });

    test('updateApplicantSignedTimestamp - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJsON = {
            result: {
                code: -2,
                errors:[
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateApplicantSignedTimestamp(iApp, dataValues, '13-4', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Applicant Signed - Error'),
            expect.anything()
        };
    });

    test('updateApplicantsignedTimestamp - includes ipAddress when provided', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '192.168.1.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateApplicantSignedTimestamp(iApp, dataValues, '13-5', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody).toHaveProperty('ipAddress', '192.168.1.1');
    });

    test('updateApplicantSignedTimestamp - excludes ipAddress when undefined', async () => {
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const putSpy = jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateApplicantSignedTimestamp(iApp, dataValues, '13-6', {});

        const putCallBody = JSON.parse(putSpy.mock.calls[o][2] as string);
        expect(putCallBody).not.toHaveProperty('ipAddress');
    });

    test('updateBillingMethod - CREDIT-CARD', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CREDIT-CARD'));

        ipaApiclient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('CreditCard');
    });

    test('updateBillingMethod - CHECKING', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));

        ipaApiclient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('ACH');
    });

    test('updateBillingMethod - SAVINGS', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));

        ipaApiclient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('ACH'):
    });

    test('updateBilling - ACH, ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreg,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123456789')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true'));
dataValues.Set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                billing: {
                    status: 'Verified',
                },
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
jest.spyon(dlxEncryptionApiclient,'encryptAccountNumber').mockResolvedValueOnce('999999');
        jest.spyOn(ipaApiclient, 'getRoutingNumberFIInfo').mockResolvedValueOnce({ name: 'FI

        await ipaApiclient.updateBilling(iApp, dataValues, '14-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Billing Response'),
            expect.anything()
        };
    });

    test('updateBilling - Card, ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CREDIT-CARD'));
        dataValues.set(
            dfi.CreditCardPaymentExpirationDate,
            new InsuranceAppDataValue(dfi.CreditCardPaymentExpirationDate, '02/2027')
        };
        dataValues.set(
            dfi.CreditCardPaymentTokenId,
            new InsuranceAppDataValue(dfi.CreditCardPaymentTokenId, '287629191')
        };
dataValues.set(dfi.CreditCardPaymentUid, new InsuranceAppDataValue(dfi.CreditCardPaymentUid, '1234'));
dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true')):
dataValues.Set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
        jest.spyOn(dlxEncryptionApiclient, 'encryptIdInfo').mockResolvedValueOnce('1234'):

        await ipaApiclient.updateBilling(iApp, dataValues, '14-2', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Billing Response'),
            expect.anything()
        };
    });

    test('updateBilling - Invalid Routing Number', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '1234')
        };
dataValues.set(dfi.BillingAchRoutingNumber, new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '12345678'));
dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        message: 'Routing number must be 9 digits long',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);
        jest.spyOn(dlxEncryptionApiclient, 'encryptAccountNumber').mockResolvedValueOnce('999');

        const result = await ipaApiclient.updateBilling(iApp, dataValues, '14-2', {});

        expect(result?.appResult?.code).toEqual(appResultCode.RC_BAD_ROUTING_NUM);
        expect(result?.appResult?.reason).toEqual('Unknown Routing Number');
        expect(result?.apiError?.code).toEqual('ERR_BAD_ROUTING_NUMBER');
    });

    test('updateBilling - Invalid Account Number Error', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreg,'15.25 Monthly'));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource,
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, 'oooo0-00')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const result = await ipaApiclient.updateBilling(iApp, dataValues, '14-2', {});

        expect(result?.appResult?.code).toEqual(appResultCode.RC_INVALID_ACCOUNT_NO);
        expect(result?.appResult?.reason).toEqual("Account Number cannot be all o's.");
        expect(result?.apiError?.code).toEqual('ERR_INVALID_ACCOUNT_NO');
    });

    test('updateBilling - Invalid Account Number Error from CAs', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
dataValues.Set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsoN = {
            result: {
                code: 602,
                errors: [
                    {
                        message: 'Account number must be between 4 and 17 digits',
                    },
                ],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
jest.spyon(insuranceAppService,'isAllowedAccountCharacters').mockReturnValueOnce(undefined):
        jest.spyOn(dlxEncryptionApiclient, 'encryptAccountNumber').mockResolvedValueOnce('999');

        const result = await ipaApiclient.updateBilling(iApp, dataValues, '14-2', {});

        expect(result?.appResult?.code).toEqual(appResultCode.RC_INVALID_ACCOUNT_NO);
        expect(result?.appResult?.reason).toEqual('Invalid Account Number');
        expect(result?.apiError?.code).toEqual('ERR_INVALID_ACCOUNT_NO');
    });

    test('updateBilling - Life Systems Timeout', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreg,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123456789')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true'));
dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
jest.spyon(dlxEncryptionApiclient,'encryptAccountNumber').mockResolvedValueOnce('999999');

        await ipaApiclient.updateBilling(iApp, dataValues, '14-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Billing - Error'),
            expect.anything()
        };
    });

    test('updateBilling - Life Systems Conflict', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123456789')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
        dataValues.set(dfi.AutoPremiumLoanProvision, new
dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):
jest.spyOn(dlxEncryptionApiclient,'encryptAccountNumber').mockResolvedValueOnce('999999');

        await ipaApiclient.updateBilling(iApp, dataValues, '14-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Billing - Error'),
            expect.anything()
        };
    });

    test('updateBilling - Life Systems Error', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,'15.25 Monthly'));
dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123456789')
        };
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        };
dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true')):
dataValues.Set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue('FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJsoN = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);
jest.spyon(dlxEncryptionApiclient,'encryptAccountNumber').mockResolvedValueOnce('999999');

        await ipaApiclient.updateBilling(iApp, dataValues, '14-3', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Update Billing - Error'),
            expect.anything()
        };
    });

    test('updatePermissionsForCancelApp - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.externalUnderwritingstatus = 'Incomplete';

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updatePermissionsForCancelApp(iApp, '10-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Cancel App From Permissions Request'),
            expect.anything()
        };
    });

    test('updatePremiums - ', async () => {
        const quote = {
            productCode: 'a',
            coverageoptions: [
                {
                    coverage: '10000',
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: '10.25',
                        },
                    ],
                },
            ],
            tieredCoverageoptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingclassDescription: 'Preferred Tobacco',
                    coverageoptions: [
                        {
                            coverage: '10000',
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: '10.25',
                                 },
                             ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSoN = JSON.stringify(quote);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const pResp = {
            payload: {
                underwriting: {
                    class: 'Preferred',
                },
            },
        as any;
        const spyInfologger = jest.spyon(logger, 'info');

        ipaApiclient['updatePremiums'J(pResp, app, dataFieldsMap, quote,'1234');

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Set Premiums based on Underwriting Class'),
            expect.anything()
        };
    });

test('updateInsuredInfo - NAIc replacement with existing insurance yes and policies', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.NaicExistingInsurance, new
dataValues.set(dfi.NaicNoticeDelivery, new InsuranceAppDataValue(dfi.NaicNoticeDelivery, 'send_with_policy'));
dataValues.set(dfi.NaicDiscontinuingQuestion, new InsuranceAppDataValue(dfi.NaicDiscontinuingQuestion, 'true'));
dataValues.set(dfi.NaicFundsQuestion, new InsuranceAppDataValue(dfi.NaicFundsQuestion,'false'));
        dataValues.set(
            'GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue(
                'GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
                JSON.stringify([
                    {
                        reasonForReplacement: 'Better coverage',
                        insurerName: 'State Farm',
                        replacementType: 'external',
                        contractPolicyNumber: 'SF-123',
                        insuredorAnnuitant: 'insured',
                        typeofCoverage: 'term',
                        amountofCoverage: '100000',
                        replacedorFinancing: 'replaced',
                    },
                    {
                        reasonForReplacement: 'Lower premium',
                        insurerName: 'Allstate',
                        replacementType: 'internal',
                        contractPolicyNumber: 'AL-456',
                        insuredorAnnuitant: 'annuitant',
                        typeofCoverage: 'whole',
                        amountofCoverage: '50o0o',
                        replacedorFinancing: 'financing',
                    },
                ]}
            }
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsoN = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"naicNoticeDelivery":"send_with_policy"'),
            null,
            null
        };
    });

    test('updateInsuredInfo - NAIC replacement existing insurance no', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'false'));
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"existingInsurance":false'),
            null,
            null
        };
    });

    test('updateInsuredInfo - NAIC replacement with empty hidden field', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'true'));
dataValues.set(dfi.NaicNoticeDelivery, new InsuranceAppDataValue(dfi.NaicNoticeDelivery, 'read_aloud'));
dataValues.set(dfi.NaicDiscontinuingQuestion, new InsuranceAppDataValue(dfi.NaicDiscontinuingQuestion, 'true'));
dataValues.set(dfi.NaicFundsQuestion, new InsuranceAppDataValue(dfi.NaicFundsQuestion,'true'));
        dataValues.set(
            'GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue('GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD', '')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        // Should pass without errors - empty policies array
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"naicDiscontinuingQuestion":true'),
            null,
            null
        };
    });

test('updateInsuredInfo - NAIC replacement discontinuing false and funds false skips policies', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'true'));
dataValues.set(dfi.NaicNoticeDelivery, new InsuranceAppDataValue(dfi.NaicNoticeDelivery, 'read_aloud'));
        dataValues.set(
            dfi.NaicDiscontinuingQuestion,
            new InsuranceAppDataValue(dfi.NaicDiscontinuingQuestion, 'false')
        };
dataValues.set(dfi.NaicFundsQuestion, new InsuranceAppDataValue(dfi.NaicFundsQuestion,'false'));
        dataValues.set(
            'GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue(
                'GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
                JSON.stringify([
                    {
                        insurerName: 'Sstate Farm',
                        contractPolicyNumber: 'SF-123',
                    },
                ]}
            }
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        // when both Q3 and Q4 are false, policies should not be populated
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.not.stringContaining('"carrierName":"State Farm"'),
            null,
            null
        };
    });

test('updateInsuredInfo - Non-NAIc replacement with existing insurance yes and policies',async ()=> {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true')):
        dataValues.set(
            dfi.NonNaicDiscontinuingQuestion,
            new InsuranceAppDataValue(dfi.NonNaicDiscontinuingQuestion, 'true')
        };
dataValues.set(dfi.NonNaicFundsQuestion, new InsuranceAppDataValue(dfi.NonNaicFundsQuestion, 'false'));
        dataValues.set(
            'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue(
                'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
                JSON.stringify([
                    {
                        reasonForReplacement: 'Better coverage',
                        insurerName: 'State Farm',
                        replacementType: 'external',
                        contractPolicyNumber: 'SF-123',
                        insuredorAnnuitant: 'insured',
                        typeofCoverage: 'term',
                        amountofCoverage: '100000',
                        replacedorFinancing: 'replaced',
                    },
                    {
                        reasonForReplacement: 'Lower premium',
                        insurerName: 'Allstate',
                        replacementType: 'external',
                        contractPolicyNumber: 'AL-456',
                        insuredorAnnuitant: 'annuitant',
                        typeofCoverage: 'whole',
                        amountofCoverage: '50000',
                        replacedorFinancing: 'financing',
                    },
                ]}
            }
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining("existingInsurance":true'),
            null,
            null
        };
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"carrierName":"State Farm"'),
            null,
            null
        };
    });

    test('updateInsuredInfo - Non-NAIC replacement existing insurance no', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'false'));
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"existingInsurance":false'),
            null,
            null
        };
    });

    test('updateInsuredInfo - Non-NAIC replacement with empty hidden field', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.NonNaicExistingInsurance, new
        dataValues.set(
            dfi.NonNaicDiscontinuingQuestion,
            new InsuranceAppDataValue(dfi.NonNaicDiscontinuingQuestion, 'true')
        };
dataValues.set(dfi.NonNaicFundsQuestion, new InsuranceAppDataValue(dfi.NonNaicFundsQuestion, 'true'));
        dataValues.set(
            'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue('GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD', '')
        };
dataValues.Set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        // Should pass without errors - empty policies array
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"naicDiscontinuingQuestion":true'),
            null,
            null
        };
    });

test('updateInsuredInfo - Non-NAIC replacement discontinuing false and funds false skipspolicies', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));
        dataValues.set(
            dfi.NonNaicDiscontinuingQuestion,
            new InsuranceAppDataValue(dfi.NonNaicDiscontinuingQuestion, 'false')
        };
dataValues.set(dfi.NonNaicFundsQuestion, new InsuranceAppDataValue(dfi.NonNaicFundsQuestion, 'false'));
        dataValues.set(
            'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue(
                'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
                JSON.stringify([
                    {
                        insurerName: 'state Farm',
                        contractPolicyNumber: 'SF-123',
                    },
                ]}
            }
        };
dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {},
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        await ipaApiclient.updateInsuredInfo(iApp, dataValues, 'g-2', {});

        // when both Q3 and Q4 are false, policies should not be populated
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.not.stringContaining('"carrierName":"State Farm"'),
            null,
            null
        };
    });

    test('updateVoicesignature - ok', async () => {
        const spyInfoLogger = jest.spyon(logger, 'info');
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-app-123';
        const voiceSessionId = 42;

        const respJSON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {,
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res):

        const request = {
            voiceSigID: voiceSessionId,
            voiceSigSource: 'Twilio',
            voiceSigDateTime: expect.any(String),
        };
        await ipaApiclient.updateVoiceSignature(iApp.externalAppId, request, 'corr-123', {);

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            'corr-123',
            expect.stringContaining(iApp.externalAppId),
            expect.stringContaining("voiceSigID":42'),
            null,
            null
        };
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining(""voiceSigSource":"Twilio"'),
            null,
            null
        };
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining('"voiceSigDateTime"'),
            null,
            null
        };
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Voice Signature Request'),
            expect.anything()
        };
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Voice Signature Response'),
            expect.anything()
        };
        expect(spyWarnLogger).not.toHaveBeenCalledwith(
            expect.stringContaining('wARN - Life App Update Voice Signature - Error'),
            expect.anything()
        };
    });

    test('updateVoicesignature - error response code', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-app-456';
        const voiceSessionId = 99;

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        COde: 'VOICE_SIGNATURE_ERROR',
                        message: 'Voice signature update failed',
                    },
                ],
            },
            payload: {},
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
         as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedValueonce(res);

        const request = {
            voiceSigID: voiceSessionId,
            voiceSigSource: 'Twilio',
            voiceSigDateTime: expect.any(String),
        };
        await ipaApiclient.updateVoiceSignature(iApp.externalAppId, request, 'corr-456', {});

        expect(microserviceFetch.put).toHaveBeenCalledwith(
            'corr-456',
            expect.stringContaining(iApp.externalAppId),
            expect.stringContaining("voiceSigID":99'),
            null,
            null
        };
        expect(microserviceFetch.put).toHaveBeenCalledwith(
            expect.anything(),
            expect.anything(),
            expect.stringContaining(*"voicesigSource":"Twilio"'),
            null,
            null
        };
        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Voice Signature Request'),
            expect.anything()
        };
        expect(spyInfoLogger).not.toHaveBeenCalledwith(
            expect.stringContaining('Life App Update Voice Signature Response'),
            expect.anything()
        };
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('wARN - Life App Update Voice Signature - Error'),
            expect.anything()
        };
    });
});
