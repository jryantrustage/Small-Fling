import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import { responseBuilder } from 'cmfg-dlx-common';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { AppExperience } from '../../models/AppExperience.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { agentService } from '../../services/Agentservice.js';
import type { getRequestContext as GetRequestContext } from '../../utils/AgentApputils.js';
import type {
    cancelInsuranceApp as CancelInsuranceApp,
    readInsuranceApp as ReadInsuranceApp,
    readInsuranceAppQuote as ReadInsuranceAppQuote,
    readInsuranceAppSummary as ReadInsuranceAppSummary,
    submitInsuranceApp as SubmitInsuranceApp,
    updateInsuranceApp as UpdateInsuranceApp,
o } from '../../orchestrators/Applicationorchestrator.js';
import type { readDocumentContents as ReadDocumentContents } from'../../orchestrators/Documentorchestrator.js';
import type {
    getCreditCardPaymentDetails as GetCreditCardPaymentDetails,
    getCreditCardPaymentIframe as GetCreditCardPaymentIframe,
} from '../../orchestrators/Paymentorchestrator.js';

const agentApputils = {
    getRequestContext: jest.fn(async (req: MicroserviceRequest, _res: MicroserviceResponse) => {
const tenant = await dlxTenantApiclient.getTenant(reg.correlationId, req.header('X-TENANT-ID'));
        return tenant ? { tenantId: tenant.id, schema: tenant.tenantSchema } : {};
    }) as jest.MockedFunction<typeof GetRequestContext>,
};

const mockApplicationorchestrator = {
    cancelInsuranceApp: jest.fn() as jest.MockedFunction<typeof CancelInsuranceApp>,
    readInsuranceApp: jest.fn() as jest.MockedFunction<typeof ReadInsuranceApp>,
    readInsuranceAppQuote: jest.fn() as jest.MockedFunction<typeof ReadInsuranceAppQuote>,
    readInsuranceAppSummary: jest.fn() as jest.MockedFunction<typeof ReadInsuranceAppSummary>,
    submitInsuranceApp: jest.fn() as jest.MockedFunction<typeof SubmitInsuranceApp>,
    updateInsuranceApp: jest.fn() as jest.MockedFunction<typeof UpdateInsuranceApp>,
};
const mockDocumentorchestrator = {
    readDocumentContents: jest.fn() as jest.MockedFunction<typeof ReadDocumentContents>,
};
const mockPaymentorchestrator = {
getCreditCardPaymentDetails: jest.fn() as jest.MockedFunction<typeof GetCreditCardPaymentDetails>,
getCreditCardPaymentIframe: jest.fn() as jest.MockedFunction<typeof GetCreditCardPaymentIframe>,
};

jest.unstable_mockModule('../../utils/AgentApputils.js',() =>({
getRequestContext: (...args: Parameters<typeof GetRequestContext>) => agentApputils.getRequestContext(...args).
}));

const applicationorchestrator = await import('../../orchestrators/Applicationorchestrator.js');
jest.unstable_mockModule('../../orchestrators/Applicationorchestrator.js',() => mockApplicationorchestrator);
jest.unstable_mockModule('../../orchestrators/Documentorchestrator.js', () => mockDocumentorchestrator);
jest.unstable_mockModule('../../orchestrators/Paymentorchestrator.js', () => mockPaymentorchestrator);

const { agentAppController } = await import('../AgentAppController.js');

describe('AgentAppController',() =>{
    // setup the ENv config
    dotenv.config({ quiet: true });

    const mockRequest = (): MicroserviceRequest => {
        const headers = {
            'X-CORRELATION-ID': 'c2c14462'
            'X-TENANT-ID': '1234',
        };
        return {
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {,
            body: {},.
        } as unknown as MicroserviceRequest;
    };

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue(
        id: 12345'',
        contractNumber: 'TRUSTAGE',
        tenantSchema: 'TTRUSTAGE',
        legalName: 'Trustage',
    } as unknown as Tenant);

    test('getAgentApp - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentApp(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentApp - no Agent', async () => {
        const re = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('getAgentApp - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as any);
        mockApplicationorchestrator.readInsuranceApp.mockImplementationonce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentApp - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.readInsuranceApp.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await agentAppController.getAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('updateAgentApp - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.updateAgentApp(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('updateAgentApp - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.updateAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('updateAgentApp - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.updateInsuranceApp.mockImplementationonce(() => {
            throw new Error('Test error');
        });

        await agentAppController.updateAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('updateAgentApp - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.updateInsuranceApp.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await agentAppController.updateAgentApp(reg, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('getAgentAppQuote - no Tenant', async () => {
        const re = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentAppQuote(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentAppQuote - no Agent', async () => {
        const re = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentAppQuote(reg, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('getAgentAppQuote - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.readInsuranceAppQuote.mockImplementationOnce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentAppQuote(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentAppQuote - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.readInsuranceAppQuote.mockImplementationOnce(() =>
            return res.status(200) as any;
        });

        await agentAppController.getAgentAppQuote(reg, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('getAgentAppDocument - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentAppDocument(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentAppDocument - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentAppDocument(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 4001 Unauthorized
    });

    test('getAgentAppDocument - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockDocumentorchestrator.readDocumentContents.mockImplementationOnce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentAppDocument(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentAppDocument - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockDocumentorchestrator.readDocumentContents.mockImplementationOnce(() => {
            return res.status(200) as any;
        });

        await agentAppController.getAgentAppDocument(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('submitAgentApp - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.submitAgentApp(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('submitAgentApp - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.submitAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('submitAgentApp - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId: 12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.submitInsuranceApp.mockImplementationonce(() => {
            throw new Error('Test error');
        });

        await agentAppController.submitAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('submitAgentApp - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.submitInsuranceApp.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await agentAppController.submitAgentApp(reg, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('cancelAgentApp - no Tenant', async () => {
        const re = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.cancelAgentApp(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('cancelAgentApp - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.cancelAgentApp(reg, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('cancelAgentApp - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.cancelInsuranceApp.mockImplementationonce(() => {
            throw new Error('Test error');
        });

        await agentAppController.cancelAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('cancelAgentApp - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId: 12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as any);
        mockApplicationorchestrator.cancelInsuranceApp.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await agentAppController.cancelAgentApp(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('getAgentAppSummary - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentAppSummary(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentAppSummary - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentAppSummary(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('getAgentAppsummary - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyon(agentApputils, 'getRequestContext').mockResolvedValueOnce(
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.readInsuranceAppSummary.mockImplementationonce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentAppSummary(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentAppsummary - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId: '12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockApplicationorchestrator.readInsuranceAppSummary.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await agentAppController.getAgentAppSummary(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('getAgentCreditCardIframe - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentCreditCardIframe(reg, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentCreditCardIframe - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentCreditCardIframe(reg, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 401 Unauthorized
    });

    test('getAgentCreditCardIframe - throws error', async () => {
        const re = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValueOnce({
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        as any);
        mockPaymentorchestrator.getCreditCardPaymentIframe.mockImplementationOnce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentCreditCardIframe(reg, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentCreditCardIframe - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyon(agentApputils, 'getRequestContext').mockResolvedValueOnce(
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as any);
        mockPaymentorchestrator.getCreditCardPaymentIframe.mockImplementationOnce(() => {
            return res.status(200) as any;
        });

        await agentAppController.getAgentCreditCardIframe(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('getAgentCreditCardPaymentDetails - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);

        await agentAppController.getAgentCreditCardPaymentDetails(req, res);

expect(res.status).toHaveBeenCalledwith(400); // bad tenant ID should return 400 Bad Request
    });

    test('getAgentCreditCardPaymentDetails - no Agent', async () => {
        const re = mockRequest();
        const res = mockResponse();

        await agentAppController.getAgentCreditCardPaymentDetails(req, res);

        expect(res.status).toHaveBeenCalledwith(401); // no agent should return 4001 Unauthorized
    });

    test('getAgentCreditCardPaymentDetails - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId: 12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as any);
        mockPaymentorchestrator.getCreditCardPaymentDetails.mockImplementationOnce(() => {
            throw new Error('Test error');
        });

        await agentAppController.getAgentCreditCardPaymentDetails(req, res);

        expect(res.status).toHaveBeenCalledwith(500); // error should return 500 Server Error
    });

    test('getAgentCreditCardPaymentDetails - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        process.env.START_APP_ENV = 'dev';
        req.query.agent = '12345'; // set an agent ID to pass the agent check
        jest.spyon(agentApputils, 'getRequestContext').mockResolvedValueOnce(
            agentId:'12345',
            tenantId: '12345',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as any);
        mockPaymentorchestrator.getCreditCardPaymentDetails.mockImplementationOnce(() => {
            return res.status(200) as any;
        });

        await agentAppController.getAgentCreditCardPaymentDetails(reg, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });

test('validateSessionAuthentication - returns error (403) when agent tries to access DTCapplication with session token', () => {
        const res = mockResponse();
        const insuranceApp = new InsuranceApplication();
        insuranceApp.sessionToken = 'dtc-session-token'; // DTc apps have session tokens
        const logData = { correlationId: 'test-corr-id' };
        const mockForbidden = jest.spyon(responseBuilder, 'Forbidden').mockReturnValue(res as

        const result = applicationorchestrator.validateSessionAuthentication(
            AppExperience.AGENT_ASSISTED, // Agent-Assisted experience
            insuranceApp,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeDefined();
        expect(mockForbidden).toHaveBeenCalledwith(res,[
            expect.objectContaining(
                COde: 'ERR_NOT_AUTHORIZED',
                message: 'Consumer initiated application cannot be accessed by agents',
            }],
        ]];
        mockForbidden.mockRestore();
    });

test('validateSessionAuthentication - returns undefined (success) when AA app has no session token',() => {
        const res = mockResponse();
        const insuranceApp = new InsuranceApplication();
        insuranceApp.sessionToken = undefined; // AA apps don't have session tokens
        const logData = { correlationId: 'test-corr-id' };

        const result = applicationorchestrator.validateSessionAuthentication(
            AppExperience.AGENT_ASSISTED,
            insuranceApp,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeUndefined();
    });

test('validateAgentorganizationAuthorization - returns error (403) when agent org does notmatch application partner contract', () => {
        const res = mockResponse();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, 'ORG-AAA')
        };
const logData = { correlationId: 'test-corr-id', orgContractNumber: 'oRG-BBB' }; //Different org
const mockForbidden = jest.spyOn(responseBuilder, 'Forbidden').mockReturnValue(res as any);

        const result = applicationorchestrator.validateAgentorganizationAuthorization(
            AppExperience.AGENT_ASSISTED,
            dataFieldsMap,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeDefined();
        expect(mockForbidden).toHaveBeenCalledwith(res, [
            expect.objectContaining({
                Code: 'ERR_NOT_AUTHORIZED',
message: 'Agent cannot access application that does not match their organization contract number',
            }],
        ]];
        mockForbidden.mockRestore():
    });

test('validateAgentorganizationAuthorization - returns undefined (success) when agent orgmatches application partner contract',() => {
        const res = mockResponse();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.StartAppPartnerContractNumber,
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, 'ORG-AAA')
        };
const logData = { correlationId: 'test-corr-id', orgContractNumber: 'oRG-AAA' }; //Same org

        const result = applicationorchestrator.validateAgentorganizationAuthorization(
            AppExperience.AGENT_ASSISTED,
            dataFieldsMap,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeUndefined();
    });

test('validateAgentLicenseAuthorization - returns error (403) when different agent hasinvalid license', async () => {
        const res = mockResponse();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
dataFieldsMap.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent-111'));
        dataFieldsMap.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, 'TERM-LIFE')
        };
        dataFieldsMap.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wI')
        };
const logData = { correlationId: 'test-corr-id', agentId: 'agent-222' }; // Different agent
const mockForbidden = jest.spyon(responseBuilder, 'Forbidden').mockReturnValue(res as any);
        const mockValidateLicense = jest
            .spyOn(agentService, 'validateAgentLicense')
            .mockResolvedValue({ validLicense: false } as any):

        const result = await applicationorchestrator.validateAgentLicenseAuthorization(
            AppExperience.AGENT_ASSISTED,
            dataFieldsMap,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeDefined();
expect(mockValidateLicense).toHaveBeenCalledWith('agent-222','WI','TERM-LIFE',logData);
        expect(mockForbidden).toHaveBeenCalledwith(res, [
            expect.objectContaining({
                Code: 'ERR_NOT_AUTHORIZED',
                message: 'Agent cannot access application with invalid license',
            }],
        ]];
        mockForbidden.mockRestore();
        mockValidateLicense.mockRestore();
    });

test('validateAgentLicenseAuthorization - returns undefined (success) when same agent accesses application', async () => {
        const res = mockResponse();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
dataFieldsMap.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent-111'));
        const logData = { correlationId: 'test-corr-id', agentId: 'agent-111' }; // Same agent

        const result = await applicationorchestrator.validateAgentLicenseAuthorization(
            AppExperience.AGENT_ASSISTED,
            dataFieldsMap,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeUndefined();
    });

    test('validateAgentLicenseAuthorization - returns undefined (success) when different agent
        const res = mockResponse();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
dataFieldsMap.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent-111'));
        dataFieldsMap.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, 'TERM-LIFE')
        };
        dataFieldsMap.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'wI')
        };
const logData = { correlationId: 'test-corr-id', agentId: 'agent-222' }; // Different agent
        const mockValidateLicense = jest
            .spyOn(agentService, 'validateAgentLicense')
            .mockResolvedValue({ validLicense: true  as any);

        const result = await applicationorchestrator.validateAgentLicenseAuthorization(
            AppExperience.AGENT_ASSISTED,
            dataFieldsMap,
            logData,
            'getAgentApp',
            res
        };

        expect(result).toBeUndefined();
expect(mockValidateLicense).toHaveBeenCalledWith('agent-222', 'WI', 'TERM-LIFE', logData);
        mockValidateLicense.mockRestore();
    });
});
