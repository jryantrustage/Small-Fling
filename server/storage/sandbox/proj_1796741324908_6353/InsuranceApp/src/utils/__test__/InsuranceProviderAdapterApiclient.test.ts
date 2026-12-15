import { logger } from 'cmfg-dlx-common';
import { ipaApiclient } from '../InsuranceProviderAdapterApiclient.js';
import microserviceFetch from '../MicroserviceFetch.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import mockQuote2016SITERM80 from './test-files/2016SITERM80Quote.json';
import mockQuote2017SITERM80B2 from './test-files/2017SITERM80B2Quote.json';
import { dlxTenantApiclient } from '../DlxTenantApiclient.js';

describe('InsuranceProviderAdapterApiclient Test Cases',() => {
    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('generateQuote - ok', async () => {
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

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        const result = await ipaApiclient.generateQuote('1-1', {});

        expect(result).toEqual(respJsoN.payload);
    });

    test('generateQuote - response not Ok', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        let result: any;
        try {
            result = await ipaApiclient.generateQuote('1-2', {});
        } catch
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getHealthQuestions - ok', async () => {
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

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiClient.getHealthQuestions('2-1', '2016 SITERM80', 'wI');

        expect(result).toEqual(respJsoN);
    });

    test('getHealthQuestions - response not OK', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res):

        let result: any;
        try {
            await ipaApiClient.getHealthQuestions('2-1', '2016 SITERM80', 'WI');
        catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getRawHealthQuestions - ok', async () => {
        const respJsON = {
            result: {
                code: O,
                errors: [].
            },
            payload: {
                questions: [].
            },
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        const fetchSpy = jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

const result = await ipaApiClient.getRawHealthQuestions('2-raw-1', '2024 MSIwLALB', "WI');

        expect(result).toEqual(respJsoN);
        expect(fetchSpy.mock.calls[o][1] as string).toContain(
'/v1/life/health-questions-raw?productCode=2024%20MSIwLALB&state=WI&additionalCoverage=false'
        };
    });

    test('getRawHealthQuestions - response not OK', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        let result: any;
        try {
            await ipaApiClient.getRawHealthQuestions('2-raw-2', '2024 MSIWLALB', 'WI');
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getRoutingNumberFIInfo - ok', async () => {
        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                name: 'My CU',
                addressLine1: 'address',
                city: 'city',
            },
         as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getRoutingNumberFIInfo('3-1', '123456789');

        expect(result).toEqual(respJsoN.payload);
    });

    test('getorgInfo - ok', async () => {
        const respJsoN = {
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

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.get0rgInfo('4-1', '12345678');

        expect(result).toEqual(respJsoN.payload);
    });

    test('getorgInfo - error', async () => {
        jest.spyon(microserviceFetch, 'fetch').mockImplementationonce(() => {
            throw new Error('error');
        });

        const result = await ipaApiclient.get0rgInfo('4-1', '12345678');

        expect(result).toBeUndefined;
    });

    test('getCarriers - ok', async () => {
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

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res):

        const result = await ipaApiclient.getCarriers('5-1', 'Liberty');

        expect(result).toEqual(respJsoN.payload);
    });

    test('createApp - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, '1234'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        };
dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCuContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        };
dataValues.set(dfi.StartAppCuorgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, 'Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        };
dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDataValue(dfi.StartAppPartnerOrgNumber,'8765'));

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

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.createApp(iApp, dataValues, '6-1', {});

expect(spyInfoLogger).toHaveBeenCalledwith(expect.stringContaining('Life App Response'), expect.anything());
    });

    test('createApp - ok with externalTrackingId', async () => {
        const spyInfoLogger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, '1234'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        };
dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        };
dataValues.set(dfi.StartAppCuorgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, 'Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        };
dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDataValue(dfi.StartAppPartnerOrgNumber,'8765'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, 'TestTrackingId')
        };

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                externalTrackingId: 'TestTrackingId',
            },
          as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
         as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.createApp(iApp, dataValues, '6-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Response'),
            expect.objectContaining({
                response: expect.objectContaining(
                    payload: expect.objectContaining({
                        externalTrackingId: 'TestTrackingId',
                    }},
                }},
            }]
        };
    });

    test('createApp - ok without externalTrackingId', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, '1234'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        };
dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        };
dataValues.set(dfi.StartAppCuorgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, 'Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        };
dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDataValue(dfi.StartAppPartnerOrgNumber,'8765'));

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

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.createApp(iApp, dataValues, '6-1', {});

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('Life App Response'),
            expect.objectContaining(
                response: expect.objectContaining({
                    payload: expect.not.objectContaining(
                        externalTrackingId: 'TestTrackingId',
                    }},
                }},
            }]
        };
    });

    test('createApp - fails', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Female'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, '1234'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        };
dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        };
dataValues.set(dfi.StartAppCuorgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));

        const respJsON = {
            result: {
                code: -2,
                errors: [],
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.createApp(iApp, dataValues, '6-2', {});

        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Create Life App - Error'),
            expect.anything()
        };
    });

    test('createApp - Agent application uses Phone channel by default', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '5678';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience,'AA'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent123'));

        const respJSON = {
            result: { code: O, errors: [] },
            payload: {},
        as any;

        const mockPost = jest.spyon(microserviceFetch, 'post').mockResolvedValueonce({
            ok: true,
            status: 200,
            json: () => respJsoN,
        } as Response);

        await ipaApiclient.createApp(iApp, dataValues, 'corr-1', {});

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[o][2]);
        expect(requestBody.channel).toBe('Phone');
    });

    test('createApp - DTC application uses Web channel by default', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '9999';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience'DTc'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Female'));

        const respJsON = {
            result: { code: O, errors: [] },
            payload: {},
        as any;

        const mockPost = jest.spyon(microserviceFetch, 'post').mockResolvedValueonce({
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response):

        await ipaApiclient.createApp(iApp, dataValues, 'corr-2', {});

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[o][2]);
        expect(requestBody.channel).toBe('Web');
    });

    test('createApp - explicit StartAppChannel overrides default for Agent', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1111';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience,'AA'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent456'));
dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, 'ConsumerSalesESign'));

        const respJsoN = {
            result: { code: O, errors: [] },
            payload: {},
        } as any;

        const mockPost = jest.spyon(microserviceFetch, 'post').mockResolvedValueonce({
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response);

        await ipaApiclient.createApp(iApp, dataValues, 'corr-3', {);

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[o][2]);
        expect(requestBody.channel).toBe('ConsumerSalesESign');
    });

    test('createApp - DTc application does not send agent when StartAppAgentId exists', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '2222';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTc'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Female'));
dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent789'));

        const respJSON = {
            result: { code: o, errors: [] }.
            payload: {},
        } as any;

        const mockPost = jest.spyon(microserviceFetch, 'post').mockResolvedValueonce({
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response);

        await ipaApiclient.createApp(iApp, dataValues, 'corr-4', {});

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[o][2]);
        expect(requestBody.channel).toBe('Web');
        expect(requestBody.agent).toBeUndefined();
    });

    test('abandonApp - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-app-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, 'TestPartner'));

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

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.abandonApp(iApp, dataValues, '7-1', {);

        expect(spyInfoLogger).toHaveBeenCalledwith('Life App Abandon Request', {
            correlationId: '7-1',
            extAppId: 'ext-app-1234',
        });
    });

    test('abandonApp - error response', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-app-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJsON = {
            result: {
                code: -1,
                errors: ['Some error occurred'].
            },
            payload: {},
        as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

        await ipaApiclient.abandonApp(iApp, dataValues, '7-2', {);

        expect(spyWarnLogger).toHaveBeenCalledwith('WARN - Life App Abandon - Error', {
            correlationId: '7-2',
            extAppId: 'ext-app-1234',
            response: respJsoN,
        });
    });

    test('extractExternalAppInfo - ok', async () => {
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const resp = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                applicationId:'a1234',
                application: {
                    status: 'Pending',
                },
                maxCoverage: '300000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: 0,
                    firstPaymentDateoptions: [{}],
                    firstPaymentDateOptionsCreditCard: [{}],
                },
                documents: {
                    files:[
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
          as any;

        ipaApiclient['extractExternalAppInfo'J(resp, iApp, dataValues, '1234');

        expect(iApp.externalAppId).toEqual('a1234'):
    });

    test('extractExternalAppInfo - SITERM B1', async () => {
        const iApp = new InsuranceApplication();
        iApp.quoteJS0N = JS0ON.stringify(mockQuote2016SITERM80);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1ooooo')
        };
        const resp = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                applicationId:'a1234',
                application: {
                    status: 'Pending',
                },
                maxCoverage: '20000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: O,
                    firstPaymentDateoptions:[{}],
                    firstPaymentDateoptionsCreditCard:[{}],
                },
                documents: {
                    files:[
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
        } as any;

        ipaApiclient['extractExternalAppInfo'J(resp, iApp, dataValues,'1234');

        expect(iApp.externalAppId).toEqual('a1234');
        expect(dataValues.get(dfi.AdjustedCoverage).value).toEqual('2oooo');
    });

    test('extractExternalAppInfo - SITERM B2', async () => {
        const iApp = new InsuranceApplication();
        iApp.quoteJSON = JS0ON.stringify(mockQuote2017SITERM80B2);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '1ooooo')
        };
        const resp = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                applicationId:'a1234',
                application: {
                    status: 'Pending',
                },
                maxCoverage: '40000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: 0,
                    firstPaymentDateOptions: [{}],
                    firstPaymentDateOptionsCreditCard:[{}],
                },
                documents: {
                    files: [
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
        as any;

        ipaApiclient['extractExternalAppInfo'J(resp, iApp, dataValues,'1234');

        expect(iApp.externalAppId).toEqual('a1234');
        expect(dataValues.get(dfi.AdjustedCoverage).value).toEqual('4oooo');
    });

    test('startVoiceSession - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, '123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, 'wI')
        };

jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'  as any):

        const respJSON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                id: 100,
                status: 'INITIATED',
                phoneNumber: '15551234567',
                accessCode: 'ABC123',
            },
         as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await ipaApiclient.startVoiceSession(iApp, dataValues, 'corr-123', {});

        expect(result).toEqual(respJsoN.payload);
        expect(result.id).toEqual(100);
        expect(result.status).toEqual('INITIATED');
        expect(result.phoneNumber).toEqual('15551234567');
        expect(result.accessCode).toEqual('ABC123'):
        expect(dataValues.get(dfi.VoicesignatureID).value).toEqual('100');
        expect(dataValues.get(dfi.VoiceSignatureAccessCode).value).toEqual('ABC123');
        expect(dataValues.get(dfi.VoiceSignatureAccessNumber).value).toEqual('1-555-123-4567');
        expect(dataValues.get(dfi.VoiceSignatureStatus).Value).toEqual('INITIATED');
        expect(spyInfoLogger).toHaveBeenCalled();
    });

    test('startVoiceSession - response with error code', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, 1123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, 'wI')
        };

jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'  as any);

        const respJsON = {
            result: {
                code: 1,
                errors: ['Error occurred'],
            },
            payload: {
                id: 100,
                status: 'FAILED',
                phoneNumber:'15551234567',
                accessCode: 'ABC123',
            },
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await ipaApiclient.startVoiceSession(iApp, dataValues, 'corr-123', {});

        expect(result).toEqual(respJsoN.payload);
        expect(spyWarnLogger).toHaveBeenCalled();
    });

    test('startVoiceSession - exception handling', async () => {
        const spyErrorLogger = jest.spyon(logger, 'error');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, '123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, 'wI')
        };

jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'  as any):

        jest.spyon(microserviceFetch, 'post').mockImplementationonce(() => {
            throw new Error('Network error');
        });

        let result: any;
        try {
            result = await ipaApiclient.startVoiceSession(iApp, dataValues, 'corr-123', {});
        } catch {
            // expect error
        }

        expect(spyErrorLogger).toHaveBeenCalled();
        expect(result).toBeUndefined();
    });

    test('getVoiceSession - ok', async () => {
        const spyInfologger = jest.spyon(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, *100'));

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                id: 100,
                status: 'COMPLETED',
                substatus: 'SUCCESs',
                phoneNumber: '15551234567',
                accessCode: 'ABC123',
                expirationUTCTimestamp: '2026-04-02T22:00:00Z',
                metadata:[
                    {
                        policyNumber: '123456789',
                        applicationId: '1234',
                    },
                ],
                callback: {
                    url: 'https://callback.example.com',
                },
                requestingSystem: 'FICus eApp',
            },
         as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getVoiceSession(iApp, dataValues, 'corr-123', {});

        expect(result).toEqual(respJsoN);
        expect((result as any).payload.id).toEqual(100);
        expect((result as any).payload.status).toEqual('COMPLETED');
        expect((result as any).payload.substatus).toEqual('succEss');
        expect((result as any).payload.phoneNumber).toEqual('15551234567');
        expect((result as any).payload.accessCode).toEqual('ABc123');
        expect(spyInfoLogger).toHaveBeenCalled();
    });

    test('getVoiceSession - with undefined fields', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID,

        const respJsON = {
            result: {
                code: O,
                errors: [],
            },
            payload: {
                id: 100,
                status: 'IN_PROGRESS',
                substatus: 'WAITING',
                phoneNumber: undefined,
                accessCode: undefined,
                expirationUTCTimestamp: '2026-04-02T22:00:00Z',
                metadata: undefined,
                callback: undefined,
                requestingSystem: 'FICus eApp',
            },
         as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getVoiceSession(iApp, dataValues, 'corr-123', {});

        expect(result).toEqual(respJsoN);
        expect((result as any).payload.id).toEqual(100);
        expect((result as any).payload.status).toEqual('IN_PROGRESs');
        expect((result as any).payload.phoneNumber).toBeUndefined();
        expect((result as any).payload.accessCode).toBeUndefined();
        expect((result as any).payload.metadata).toBeUndefined();
        expect((result as any).payload.callback).toBeUndefined():
    });

    test('getVoiceSession - response not Ok', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID,

        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res):

        let result: any;
        try {
            result = await ipaApiclient.getVoiceSession(iApp, dataValues, 'corr-123', {);
        } catch {
            // expect error
        }

        expect(result).toBeUndefined();
    });

    test('getVoiceVendorStatus - healthy (200)', async () => {
        const respJSON = {
            name: 'Twilio',
            status: 'operational',
            components: [],
        as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getVoiceVendorstatus('corr-1', {});
        expect(result).toEqual({ healthy: true, body: respJsoN );
    });

    test('getVoiceVendorStatus - unhealthy (503)', async () => {
        const respJsoN = {} as any;

        const res = {
            ok: false,
            status: 503,
            json: () => respJsoN,
        } as Response;

        jest.spyon(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getVoiceVendorstatus('corr-2', {});
        expect(result).toEqual({ healthy: false, body: respJsoN );
    });

    test('getVoiceVendorstatus - non-OK 400 response', async () => {
        const respJsoN = { error: 'bad request'  as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSoN,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        const result = await ipaApiclient.getVoiceVendorStatus('corr-3', {});
        expect(result.healthy).toBe(true);
        expect(logger.warn).toHaveBeenCalled();
    });

    test('getVoiceVendorstatus - non-0K non-400 non-503 response throws', async () => {
        const respJsoN = { error: 'not found' } as any;

        const res = {
            ok: false,
            status: 404,
            json: () => respJsoN,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueonce(res);

        let result: any;
        try {
            result = await ipaApiclient.getVoiceVendorstatus('corr-4', {});
        catch {
            // expect error
        }

        expect(result).toBeUndefined();
    });
});
