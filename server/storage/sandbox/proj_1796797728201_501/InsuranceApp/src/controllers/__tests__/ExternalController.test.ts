import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { dlxProductMgmtApiclient } from '../../utils/DlxProductMgmtApiclient.js';
import { dlxAppFormMgmtApiclient } from '../../utils/DlxAppFormMgmtApiclient.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { notificationContext } from '../../utils/NotificationContext.js';
import { progressupdater } from '../../utils/progress/ProgressUpdater.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';
import { productConfigutils } from '../../utils/ProductConfigutils.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { entitystateHubProducer } from '../../eventhub/EntitystateHubProducer.js';
import { dlxEncryptionApiclient } from '../../utils/DlxEncryptionApiclient.js';
import type { checkCaptcha as CheckCaptcha } from '../../utils/Captchautils.js';
import type { getRequestContext as GetRequestContext } from '../../utils/AgentApputils.js';
import type { createInsuranceApp as CreateInsuranceApp  from'../../orchestrators/Applicationorchestrator.js';

const mockCheckCaptcha = jest.fn() as jest.MockedFunction<typeof CheckCaptcha>;
const mockCreateInsuranceApp = jest.fn() as jest.MockedFunction<typeof createInsuranceApp>;
const insuranceAppControllerUtils = {
    extractDataFieldsFromSegments: jest.fn(),
    inflateSegments: jest.fn(),
};
const realInsuranceAppControllerUtils = await import('../../utils/InsuranceAppControllerUtils.js');
const agentAppControllerutils = {
    getRequestContext: jest.fn(async (req: MicroserviceRequest, _res: MicroserviceResponse) => {
const tenant = await dlxTenantApiclient.getTenant(req.correlationId, req.header('X-TENANT-ID'));
        return tenant ? { tenantId: tenant.id, schema: tenant.tenantSchema  : {;
    }) as jest.MockedFunction<typeof GetRequestContext>,
};

jest.unstable_mockModule('../../utils/InsuranceAppControllerUtils.js',() => ({
      .realInsuranceAppControllerUtils,
       .insuranceAppControllerUtils,
}));
jest.unstable_mockModule('../../utils/Captchautils.js',() =>({
    checkCaptcha: mockCheckCaptcha,
}));
jest.unstable_mockModule('../../utils/AgentApputils.js',() =>({
    getRequestContext: (...args: Parameters<typeof GetRequestContext>) =>
        agentAppControllerUtils.getRequestContext(...args),
}));

const applicationorchestrator = await import('../../orchestrators/Applicationorchestrator.js');
jest.unstable_mockModule('../../orchestrators/Applicationorchestrator.js', () => ({
    createInsuranceApp: mockCreateInsuranceApp,
}));

const { startInsuranceApplication, getApplicationstatusByExternalId, getApplicationstatusesByExternalIds } =
    await import('../ExternalController.js');

mockCreateInsuranceApp.mockImplementation((...args) => applicationorchestrator.createInsuranceApp(...args));

describe('ExternalController',() => {
    dotenv.config({ quiet: true });

    const correlationId: string = 'c2c14462-3f8e-4243-8462-a06f3c7863f5';
    const sessionId: string = '83abda59-8d2d-4b74-a7a7-25f0692ca535';

    const mockResponse = (): MicroserviceResponse => {
        const res = { as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockHeaders = {
         'X-CORRELATION-ID': correlationId,
         'X-SESSION-ID': sessionId,
        'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
        'X-INSURANCE-F0RM-ID':'6b052331-cf66-46b7-8424-89219b123fb4',
    };

    const mockRequest = (headers = mockHeaders): MicroserviceRequest => {
        return
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {},
            body: {}.
            ip: 127.0.0.1',
        as unknown as MicroserviceRequest;
    };

    jest.spyOn(dlxProductMgmtApiclient, 'getCoreProductConfig').mockResolvedValue({ id: '1' });
    jest.spyOn(dlxAppFormMgmtApiclient, 'getFormIdForProduct').mockResolvedValue('1');
    jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue(
        phoneNumber: '1234567890'
        isDlxLicensed: true,
        tenantSchema: '04811978',
        legalName:'Julio',
    } as unknown as Tenant);
    jest.spyOn(dlxEncryptionApiclient, 'encryptIdInfo').mockResolvedValue('1234');
jest.spyOn(insuranceAppRepo, 'getInsuranceAppFromTemplateAsync').mockResolvedValue(newInsuranceApplication());
    jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1):
    jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockResolvedValue(1):
    jest.spyOn(insuranceSegmentRepo, 'insertInsuranceSegmentAsync').mockResolvedValue(1);
    insuranceAppControllerUtils.extractDataFieldsFromSegments.mockReturnValue(new Map());
    insuranceAppControllerUtils.inflateSegments.mockImplementation();
    jest.spyon(notificationContext, 'notify').mockImplementation();
    jest.spyOn(progressUpdater, 'updateProgress').mockImplementation();

    beforeEach(() => {
        jest.clearAllMocks();
        mockCheckCaptcha.mockResolvedValue(undefined);
    });


       startInsuranceApplication


    test('startInsuranceApplication - Invalid Tenant', async () => {
        const req = mockRequest();
        const rsp = mockResponse();

        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' };

        jest.spyon(responseBuilder, 'InternalServerError');
        const spyErrorLogger = jest.spyon(logger, 'error');
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(null);

        await startInsuranceApplication(req, rsp);

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('Tenant Record Not Available'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Invalid appExperience', async () => {
        const req = mockRequest();
        const rsp = mockResponse();

        req.body = {
            productCode: '2016 SITERM80',
            appExperience: 'INVALID',
        };

        jest.spyon(responseBuilder, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');
        const spyCreateInsuranceApp = mockCreateInsuranceApp;

        await startInsuranceApplication(req, rsp);

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('invalidappExperience'), expect.anything());
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
        expect(spyCreateInsuranceApp).not.toHaveBeenCalled();
    });

test('startInsuranceApplication - AA non-prod forwards query agent/org to createInsuranceApp', async () => {
        const reg = mockRequest();
        const rsp = mockResponse();

        req.query = {
            agent: 'agent-12345',
            org:'org-987654',
        };
        req.body = {
            productCode: '2016 SITERM80',
            appExperience: 'AA',
        };

        process.env.START_APP_ENV = 'dev';

        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce({
            id: 'tenant-id-1',
            contractNumber: 'TEST1234',
            defaultZipCode: '53703',
            legalName:'Julio',
            tenantSchema: 'T04811978',
        } as unknown as Tenant):
        jest.spyOn(agentAppControllerUtils, 'getRequestContext').mockResolvedValueOnce({
            agentId:'agent-12345',
            orgContractNumber:'org-987654',
        as any);

        const spyCreateInsuranceApp = mockCreateInsuranceApp.mockResolvedValueOnce(rsp);

        await startInsuranceApplication(req, rsp);

        expect(spyCreateInsuranceApp).toHaveBeenCalledwith(
            req,
            rsp,
            'AA'.
            'startInsuranceApplication',
            expect.objectContaining(
                agentId:'agent-12345',
                orgContractNumber: 'org-987654',
            }]
        };

        process.env.START_APP_ENV = undefined;
    });

    test('startInsuranceApplication - No Product Code', async () => {
        const reg = mockRequest();
        const rsp = mockResponse();
        req.body = { appExperience: 'DTc' };

        jest.spyOn(responseBuilder, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('missing or invalid productCode'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Bad Product Code', async () => {
        const reg = mockRequest();
        const rsp = mockResponse();

        req.body = { productCode: 'ABC', appExperience: 'DTC' };

        jest.spyOn(responseBuilder, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');
jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce(undefined):

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('core product not found'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Invalid Form', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' :

        jest.spyOn(responseBuilder, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');
jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
        jest.spyon(insuranceAppRepo,

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('undefined Insurance Form'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Missing Required Fields - No State or Zip', async () => {
        const re = mockRequest();
        const rsp = mockResponse();

        Object.defineProperty(req, 'ip', { value: '123.123.123.123' );
        req.body = {
            productCode: '2017 SITERM80 B2',
            appExperience: 'DTC',
            dataFieldValues: [{ fieldCode: 'FIELD-A-FIELD', value: 'field value' }],
        };

        const spywarnogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'BadRequest');

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyOn(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([]);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('missing state abbreviation or zip code'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Invalid Optional Fields - Invalid ssN', async () => {
        const req = mockRequest();
        const rsp = mockResponse();

        Object.defineProperty(req, 'ip', { value: '123.123.123.123' });
        req.body = {
            productCode: '2017 SITERM80 B2',
            appExperience: 'DTC',
            applicant: { socialSecurityNumber: '32143123' },
            dataFieldValues: [{ fieldCode: 'FIELD-A-FIELD', value: 'field value' }],
        };

        const spyInfologger = jest.spyon(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyOn(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([]);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);

        await startInsuranceApplication(req, rsp);

expect(spyInfoLogger).toHaveBeenCalledwith(expect.stringContaining('Invalid SsN'), expect.anything());
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - No State for Postal Code', async () => {
        const req = mockRequest();
        const rsp = mockResponse();

        Object.defineProperty(req, 'ip', { value: '123.123.123.123' });
        req.body = {
            productCode: '2017 SITERM80 B2',
            appExperience: 'DT',
            applicant: { postalCode: '60000' ,
            dataFieldValues: [{ fieldCode: 'FIELD-A-FIELD', value: 'field value' }],
        };

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyOn(responseBuilder, 'BadRequest');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([]);
        jest.spyon(progressUpdater, 'updateProgressOnstart').mockResolvedValueOnce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
        jest.spyOn(insuranceAppService, 'validateAppFields').mockReturnValueOnce(undefined):
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
        jest.spyOn(insuranceAppService, 'fetchLocationFromZip').mockResolvedValueOnce({});

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('state not found for provided zip'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Invalid email', async () => {
        const re = mockRequest();
        const rsp = mockResponse();

        0bject.defineProperty(req, 'ip', { value: '123.123.123.123' );
        req.body = {
            productCode: '2017 SITERM80 B2',
            appExperience: 'DTC',
            applicant: { postalCode: '60002', emailAddress: 'bob' },
            dataFieldValues: [{ fieldCode: 'FIELD-A-FIELD', value: 'field Value' }],
        };

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'BadRequest');

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyOn(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([]);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyOn(insuranceAppService, 'fetchLocationFromZip').mockResolvedValueOnce({ state:'IL', city: 'Chicago' });

        await startInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('email address invalid based on regex'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - error creating app', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' };

        const spyErrorLogger = jest.spyon(logger, 'error');
        jest.spyon(responseBuilder, 'InternalServerError');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressOnstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({);
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockResolvedValueOnce(1);
        jest.spyOn(insuranceSegmentRepo, 'insertInsuranceSegmentAsync').mockResolvedValue(1);
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce({
            result: { code: o },
            payload: { questions: [{ code: 'code1', answerType: 'yes-no' }] },
        });
        jest.spyOn(ipaApiclient, 'createApp').mockImplementationonce(() => {
            throw new Error('error');
        });

        await startInsuranceApplication(req, rsp);

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('creating App in Life services'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalled();
    });

    test('startInsuranceApplication - error converting data while saving app', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' :

        jest.spyon(responseBuilder, 'BadRequest');

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce(
            result: { code: o },
            payload: { questions: [{ code: 'code1', answerType: 'yes-no' }] },
        });
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationonce(() => {
            throw new Error('converting data');
        });

        await startInsuranceApplication(req, rsp);

        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - error invalid number while saving app', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' };

        jest.spyon(responseBuilder, 'BadRequest');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressOnstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce({
            result: { code: o },
            payload: { questions: [ code: 'code1', answerType: 'yes-no' }] },
        });
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationonce(() => {
            throw new Error('invalid number');
        });

        await startInsuranceApplication(req, rsp);

        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

test('startInsuranceApplication - error foreign key constraint while saving app', async ()
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' };

        jest.spyon(responseBuilder, 'BadRequest');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
        jest.spyon(insuranceAppService,
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined);
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce({
            result: { code: o },
            payload: { questions: [{ code: 'code', answerType: 'yes-no' }] },
        });
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationonce(() => {
            throw new Error('insurance_form_id foreign key constraint');
        });

        await startInsuranceApplication(req, rsp);

        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('startInsuranceApplication - error while saving app', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' };

        jest.spyon(responseBuilder, 'InternalServerError');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyOn(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([]);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map());
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({);
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationonce(() => {
            throw new Error('SQL error');
        });

        await startInsuranceApplication(req, rsp);

        expect(responseBuilder.InternalServerError).toHaveBeenCalled();
    });

    test('startInsuranceApplication - Success', async () => {
        const req = mockRequest();
        const rsp = mockResponse();
        req.body = { productCode: '2016 SITERM80', appExperience: 'DTC' ;

        const spyInfologger = jest.spyon(logger, 'info');

jest.spyon(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockResolvedValueOnce(1);
        jest.spyOn(insuranceSegmentRepo, 'insertInsuranceSegmentAsync').mockResolvedValue(1);
        jest.spyOn(ipaApiclient, 'createApp').mockResolvedValueOnce(undefined);
        jest.spyOn(entityStateHubProducer, 'publishEvent').mockResolvedValueOnce();
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce({
            result: { code: o },
            payload: { questions: [ code: 'code1', answerType: 'yes-no' }] },
        });

        await startInsuranceApplication(req, rsp);

expect(spyInfoLogger).toHaveBeenCalledwith(expect.stringContaining('Publish event'), expect.anything());
    });

test('startInsuranceApplication - uses raw health questions endpoint for TAwL products',async () =>
        const req = mockRequest();
        const rsp = mockResponse();

        req.body = {
            productCode: '2024 MSIWLALB',
            applicant: {
                state: 'WI',
            },
            appExperience: 'DTC',
        };

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressOnstart').mockResolvedValueonce();
jest.spyon(insuranceAppService,'verifyRequiredAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockResolvedValueOnce(1);
        jest.spyOn(insuranceSegmentRepo, 'insertInsuranceSegmentAsync').mockResolvedValue(1);
        jest.spyOn(ipaApiclient, 'createApp').mockResolvedValueOnce(undefined);
        jest.spyOn(entitystateHubProducer, 'publishEvent').mockResolvedValueOnce()

const getRawHealthQuestionsSpy = jest.spyOn(ipaApiclient, 'getRawHealthQuestions').mockResolvedValueOnce({
            result: { code: o },
            payload: {
                questions: [
                    {
                        questionId: 'Q_Med_CustomQuestion',
                        description: 'Some raw question',
                    },
                ],
            },
        });
const getHealthQuestionsSpy = jest.spyOn(ipaApiclient, 'getHealthQuestions').mockResolvedValueOnce({
            result: { code: o },
            payload: { questions: [] },
        });

        await startInsuranceApplication(req, rsp);

expect(getRawHealthQuestionsSpy).toHaveBeenCalledwith(correlationId, '2024 MSIwLALB', expect.any(String));
        expect(getHealthQuestionsSpy).not.toHaveBeenCalled();
    });


       startInsuranceApplication - AA experience (previously startAgentApp)


    test('startInsuranceApplication - AA - no Tenant', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.body = { appExperience: 'AA' };
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(undefined);
        jest.spyon(responseBuilder, 'InternalServerError');

        await startInsuranceApplication(req, res);

        expect(responseBuilder.InternalServerError).toHaveBeenCalled();
    });

    test('startInsuranceApplication - AA - no Agent', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.body = { appExperience: 'AA' };

        await startInsuranceApplication(req, res);

        expect(res.status).toHaveBeenCalledwith(401);
    });

    test('startInsuranceApplication - AA - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.body = { appExperience: 'AA' };
jest.spyOn(agentAppControllerUtils, 'getRequestContext').mockResolvedValueonce({ agentId: '12345'  as any);
        mockCreateInsuranceApp.mockImplementationOnce(() => {
            throw new Error('Test error');
        });

        await startInsuranceApplication(req, res);

        expect(res.status).toHaveBeenCalledwith(500);
    });

    test('startInsuranceApplication - AA - success', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.body = { appExperience: 'AA' };
jest.spyOn(agentAppControllerUtils, 'getRequestContext').mockResolvedValueonce({ agentId: '12345'  as any);
        mockCreateInsuranceApp.mockImplementationonce(() => {
            return res.status(200) as any;
        });

        await startInsuranceApplication(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
    });


       getApplicationStatusByExternalId


    describe('getApplicationstatusByExternalId',() => {
        const mockExternalApp = new InsuranceApplication();
        mockExternalApp.insuranceAppId = '33333333-3333-4444-9999-333333333333';
        mockExternalApp.recordstate = 'In Progress';
        mockExternalApp.cobrandContractNumber = 'PARTNER123';

test('returns 200 with redirect URL when app found and redirect refreshed', async () =>
            const req = mockRequest();
            const res = mockResponse();
            req.params.externalAppId = 'cas-ext-id-001';

jest.spyOn(insuranceAppRepo,'getInsuranceAppByExternalIdAsync').mockResolvedValue(mockExternalApp);
            jest.spyOn(insuranceAppRepo, 'refreshRedirectIdAsync').mockResolvedValue(1);

            await getApplicationstatusByExternalId(req, res);

            expect(res.status).toHaveBeenCalledwith(200);
            expect(res.send).toHaveBeenCalledwith(
                expect.objectContaining({
                    applicationId: 'cas-ext-id-001',
                    url: expect.stringContaining('rid='),
                }}
            };
        });

        test('returns 200 with pid param when cobrandContractNumber is set', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.params.externalAppId = 'cas-ext-id-002';

jest.spyOn(insuranceAppRepo,'getInsuranceAppByExternalIdAsync').mockResolvedValue(mockExternalApp);
            jest.spyOn(insuranceAppRepo, 'refreshRedirectIdAsync').mockResolvedValue(1);

            process.env.REDIRECT_URL_BASE = 'http://localhost:3030/application';
            await getApplicationstatusByExternalId(req, res);

            expect(res.send).toHaveBeenCalledwith(
                expect.objectContaining({
                    url: expect.stringContaining('pid=PARTNER123'),
                }}
            };
        });

        test('returns 404 when app not found', async () => {
            const reg = mockRequest();
            const res = mockResponse();
            req.params.externalAppId = 'cas-not-found';

            responseBuilder.NotFound = jest.fn().mockReturnValue(res);
jest.spyon(insuranceAppRepo,'getInsuranceAppByExternalIdAsync').mockResolvedValue(undefined):

            await getApplicationstatusByExternalId(req, res);

            expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
        });

        test('returns 500 when rowCount is not 1 after redirect refresh', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.params.externalAppId = 'cas-ext-id-003';

            responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);
jest.spyOn(insuranceAppRepo,'getInsuranceAppByExternalIdAsync').mockResolvedValue(mockExternalApp);
            jest.spyOn(insuranceAppRepo, 'refreshRedirectIdAsync').mockResolvedValue(o);

            await getApplicationstatusByExternalId(req res);

            expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
        });

        test('returns 500 on unexpected error', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.params.externalAppId = 'cas-ext-id-error';

            responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);
jest.spyOn(insuranceAppRepo,'getInsuranceAppByExternalIdAsync').mockRejectedValue(new Error('DB error'));

            await getApplicationstatusByExternalId(req, res);

            expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
        });
    });


       getApplicationStatusesByExternalIds


    describe('getApplicationstatusesByExternalIds',() => {
        const mockApp1 = new InsuranceApplication();
        mockApp1.insuranceAppId = '44444444-4444-4444-9999-444444444444';
        mockApp1.externalAppId = 'cas-batch-id-1';
        mockApp1.cobrandContractNumber = 'PARTNER123';

        const mockApp2 = new InsuranceApplication();
        mockApp2.insuranceAppId = '55555555-5555-4444-9999-555555555555';
        mockApp2.externalAppId = 'cas-batch-id-2';
        mockApp2.cobrandContractNumber = null;

        test('returns 200 with array of redirect URLs for valid app IDs', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.body = { applicationIds: ['cas-batch-id-1', 'cas-batch-id-2'] };

jest.spyOn(insuranceAppRepo,'getInsuranceAppsByExternalIdsAsync').mockResolvedValue([mockApp1, mockApp2]);
            jest.spyOn(insuranceAppRepo, 'refreshRedirectIdAsync').mockResolvedValue(1);

            await getApplicationstatusesByExternalIds(req, res);

            expect(res.status).toHaveBeenCalledwith(200);
            expect(res.send).toHaveBeenCalledwith(
                expect.arrayContaining([
expect.objectContaining({ applicationId: 'cas-batch-id-1', url: expect.stringContaining('rid=') }),
expect.objectContaining({ applicationId: 'cas-batch-id-2', url: expect.stringContaining('rid=') }),
                ]}
            };
        });

        test('returns 400 when applicationIds is empty array', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.body = { applicationIds: [] };

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res):

            await getApplicationstatusesByExternalIds(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalled();
        });

        test('returns 400 when applicationIds is missing', async (() => {
            const req = mockRequest();
            const res = mockResponse();
            req.body = {};

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res);

            await getApplicationstatusesByExternalIds(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalled();
        });

        test('skips app when refreshRedirect rowCount is not 1', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.body = { applicationIds: ['cas-batch-id-1'] ;

jest.spyOn(insuranceAppRepo,'getInsuranceAppsByExternalIdsAsync').mockResolvedValue([mockApp1]);
            jest.spyOn(insuranceAppRepo, 'refreshRedirectIdAsync').mockResolvedValue(0);

            await getApplicationstatusesByExternalIds(req, res);

            expect(res.status).toHaveBeenCalledwith(200);
            expect(res.send).toHaveBeenCalledwith([]);
        });

        test('returns 500 on unexpected error', async () => {
            const req = mockRequest();
            const res = mockResponse();
            req.body = { applicationIds: ['cas-batch-id-1'] };

            responseBuilder.InternalServerError = jest.fn().mockReturnValue(res):
jest.spyon(insuranceAppRepo,'getInsuranceAppsByExternalIdsAsync').mockRejectedValue(new Error('DB error'));

            await getApplicationstatusesByExternalIds(req, res);

            expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
        });
    });
});
