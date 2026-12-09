import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { dlxEncryptionApiclient } from '../../utils/DlxEncryptionApiclient.js';
import type { checkCaptcha as CheckCaptcha } from '../../utils/Captchautils.js';
import { appResultCode } from '../../models/AppResult.js';
import {
    APP_STATE_RATE_LIMIT_REACHED,
    APP_STATE_IN_PROGRESS,
    APP_STATE_CANCELED,
    APP_STATE_EXPIRED,
} from '../../models/InsuranceAppstates.js';
import { responseBuilderwithAppResult } from '../../utils/ResponseBuilderwithAppResult.js';
import { AppExperience } from '../../models/AppExperience.js';

const mockCheckCaptcha = jest.fn() as jest.MockedFunction<CheckCaptcha>;
const mockInsuranceAppRepo = {
    updateInsuranceAppAsync: jest.fn(),
    getConsumerInsuranceAppAsync: jest.fn(),
    getInsuranceAppInfoFromRedirectAsync: jest.fn(),
    updateInsuranceAppFromLifeAsync: jest.fn(),
    updateInsuranceAppstateAsync: jest.fn(),
    updateInsuranceAppResultCodeAsync: jest.fn(),
    getInsuranceAppFromTemplateAsync: jest.fn(),
    createInsuranceAppAsync: jest.fn(),
};
const mockInsuranceSegmentRepo = {
    getSegmentsForInsuranceAsync: jest.fn(),
    updateInsuranceSegmentsAsync: jest.fn(),
    updateInsuranceSegmentAsync: jest.fn(),
};
const mockAuthorizationutils = {
    isConsumerRole: jest.fn(() => true),
    getRoleFromJwt: jest.fn(() => 'Consumer'),
    getTenantIdFromJwt: jest.fn(() => '12341234-1234-1234-1234-123412341234'),
    getConsumerIdFromJwt: jest.fn(() => ^11111111-1111-4444-9999-111111111111''),
    getContractNumberFromJwt: jest.fn(() => 'TEST1234'),
    getJwt: jest.fn(() => 'mock-JwT'),
    getUserFromJwt: jest.fn(() => 'user'),
    getSchemaFromJwt: jest.fn(),
};

jest.unstable_mockModule('../../repositories/InsuranceAppRepo.js', () => ({
    insuranceAppRepo: mockInsuranceAppRepo,
}));
jest.unstable_mockModule('../../repositories/InsuranceSegmentRepo.js', () => ({
    insuranceSegmentRepo: mockInsuranceSegmentRepo,
}));
jest.unstable_mockModule('../../utils/Authorizationutils.js', () => mockAuthorizationutils);
jest.unstable_mockModule('../../utils/Captchautils.js',() => ({
    checkCaptcha: mockCheckCaptcha,
}));

const { insuranceAppRepo } = await import('../../repositories/InsuranceAppRepo.js');
const { insuranceSegmentRepo } = await import('../../repositories/InsuranceSegmentRepo.js');
const {
    getInsuranceAppCurrentstate,
    getInsuranceAppQuote,
    getInsuranceAppSummary,
    submitInsuranceApplication,
    cancelInsuranceApplication,
= await import('../DirectToConsumerController.js');

describe('DirectToConsumerController Get Test Cases', () => {
    beforeEach(() => {
        process.env.LOG_LEVEL = 'debug';
        mockCheckCaptcha.mockResolvedValue(undefined);
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    mockAuthorizationutils.getSchemaFromJwt.mockReturnValueOnce(null as unknown as string);

    jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
        id: '1234',
        phoneNumber: '1234567890',
        isDlxLicensed: true,
        tenantSchema: 'TTRUSTAGE',
        legalName: 'Trustage',
    } as unknown as Tenant);

    jest.spyOn(dlxEncryptionApiclient, 'encryptIdInfo').mockResolvedValue('encrypted-ip');
    jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);

    jest.spyOn(dynamicTemplateUpdater, 'update').mockImplementation();

    const correlationId = 'c2c14462-3f8e-4243-8462-a06f3c7863f5';
    const sessionId = '83abda59-8d2d-4b74-a7a7-25f0692ca535';

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest => {
        const headers = {
            'X-CORRELATION-ID': correlationId,
            'X-SESSION-ID': '123',
            'X-TENANT-ID': '1234',
            'X-CONSUMER-ID':'11111111-1111-4444-9999-111111111111',
        };
        return {
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {},
            body: {},
         as unknown as MicroserviceRequest;
    };

    const mockRequestwithSession = (): MicroserviceRequest => {
        const headers = {
            'X-CORRELATION-ID': correlationId,
            'X-SESSION-ID': sessionId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-INSURANCE-F0RM-ID': '6b052331-cf66-46b7-8424-89219b123fb4',
        };
        return
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {},
            body: {},
            ip: *127.0.0.1',
        } as unknown as MicroserviceRequest;
    };

    const mockInsuranceApp = new InsuranceApplication();
    mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
    mockInsuranceApp.sessionToken = 123';
    mockInsuranceApp.progressJsoN = '{}';
    mockInsuranceApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-FIRST-NAME","Value":"First"},{"fieldCode":"FIELD-LAST-NAME","Value":"Last"},{"fieldCode":"FIELD-DATE-0F-BIRTH","value":"10/10/1970"}.{"fieldCode":"FIELD-SSN","value":"123-45-6789"},{"fieldCode":"FIELD-LOAN-TYPE","value":"VEHICLE"},{"fieldCode":"FIELD-LOAN-AMOUNT-REQUESTED","value":"200"]';
    mockInsuranceApp.traversalSequence = ['(1,1)'];

    const fullMockInsuranceApp = new InsuranceApplication();
    fullMockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
    fullMockInsuranceApp.sessionToken = '123';
    fullMockInsuranceApp.complete = false;
    fullMockInsuranceApp.recordstate = 'In Progress';
fullMockInsuranceApp.progressJsoN = '{ "currentSection":1, "currentSegment":1, "progressItemlist":[] }';
    fullMockInsuranceApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-FIRST-NAME","value":"First"},{"fieldCode":"FIELD-LAST-NAME","Value":"Last"},{"fieldCode":"FIELD-DATE-0F-BIRTH","value":"10/10/1970"}.{"fieldCode":"FIELD-SSN","value":"123-45-6789"},{"fieldCode":"FIELD-LOAN-TYPE","value":"VEHICLE"},{"fieldCode":"FIELD-LOAN-AMOUNT-REQUESTED","value":"200"]';
    fullMockInsuranceApp.traversalSequence = ['(1,1)'];

    const fullMockSegment = new InsuranceSegment();
    fullMockSegment.sectionNumber = 1;
    fullMockSegment.segmentNumber = 1;
    fullMockSegment.segmentJsoN = '{ "sectionNumber":1, "segmentNumber":1 }';
    fullMockInsuranceApp.segments = [fullMockSegment];


       getInsuranceAppCurrentState


    test('Get Insurance App - No Session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': correlationId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
        };
        const request: MicroserviceRequest = {
            correlationId: noSessionHeaders['X-CORRELATION-ID'],
            header: jest.fn((key) => noSessionHeaders[key]),
            query: {},
            params: {},
            body: {},
        } as unknown as MicroserviceRequest;

        const res = mockResponse();
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppCurrentstate(request, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App - Invalid Session', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = 'some-other-session-id';

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppCurrentstate(reg, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = '123';
        fullMockInsuranceApp.externalAppStatus = 'InProgress';
        fullMockInsuranceApp.externalAppSubstatus = 'InProgress':
        fullMockInsuranceApp.recordstate = 'Started';
        fullMockInsuranceApp.externalUnderwritingStatus = 'Incomplete';

        const spyLogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);
        const spyLifeRead = jest.spyOn(ipaApiclient, 'readCurrentCasApp');
        spyLifeRead.mockResolvedValue(1);

        await getInsuranceAppCurrentstate(req, res);

        expect(mockCheckCaptcha).not.toHaveBeenCalled();
        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).toHaveBeenCalled():
        expect(spyLifeRead).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('Get Insurance App - using redirect ID', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.redirectId = 'R-1234';
        fullMockInsuranceApp.sessionToken = '123';

        const spylogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getInsuranceAppInfoFromRedirectAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppCurrentstate(req, res);

        expect(mockCheckCaptcha).toHaveBeenCalledwith(
            expect.anything(),
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'read',
            undefined,
            expect.anything()
        };
        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).toHaveBeenCalled():
        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('rejects a failed redirect assessment without consuming the redirect', async () => {
        const reg = mockRequest();
        const res = mockResponse();
        req.params.redirectId = 'R-1234';
        mockCheckCaptcha.mockResolvedValueOnce(res):

        await getInsuranceAppCurrentstate(reg, res);

        expect(mockCheckCaptcha).toHaveBeenCalled():
expect(mockInsuranceAppRepo.getInsuranceAppInfoFromRedirectAsync).not.toHaveBeenCalled();
    });

    test('Get Insurance App - unknown Insurance App ID', async () => {
        const re = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(undefined);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppCurrentstate(req, res);

        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spylogger = jest.spyon(logger, 'error');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockImplementation(() => {
            throw new Error('Test Error');
        });
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        await getInsuranceAppCurrentstate(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(500);
    });


       getInsuranceAppQuote


    test('Get Insurance App Quote - No Session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': correlationId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
        };
        const request: MicroserviceRequest = {
            correlationId: noSessionHeaders['X-CORRELATION-ID'],
            header: jest.fn((key) => noSessionHeaders[key]),
            query: {},
            params: {},
            body: {}.
        } as unknown as MicroserviceRequest;

        const res = mockResponse();
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppQuote(request, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Quote - Invalid Session', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = 'some-other-session-id';

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppQuote(req, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Quote', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = '123';

        const spyLogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppQuote(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('Get Insurance App Quote - unknown Insurance App ID', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(undefined);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppQuote(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Quote - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spylogger = jest.spyon(logger, 'error');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockImplementation(() => {
            throw new Error('Test Error');
        });
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        await getInsuranceAppQuote(req, res);

        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).not.toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(500);
    });


       getInsuranceAppSummary


    test('Get Insurance App Summary - No Session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': correlationId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
        };
        const request: MicroserviceRequest = {
            correlationId: noSessionHeaders['X-CORRELATION-ID'],
            header: jest.fn((key) => noSessionHeaders[key]),
            query: {},
            params: {},
            body: {},
        as unknown as MicroserviceRequest;

        const res = mockResponse();
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppSummary(request, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Summary - Invalid Session', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = 'some-other-session-id';

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppSummary(req, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Summary', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = '123';
        fullMockInsuranceApp.externalAppstatus = 'Approved';
        fullMockInsuranceApp.externalAppSubstatus = 'Submitted';

        const spyLogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);

        await getInsuranceAppSummary(req, res);

        expect(mockCheckCaptcha).not.toHaveBeenCalled();
        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('Get Insurance App Summary - read status from Life Systems', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = '123';
        fullMockInsuranceApp.externalAppStatus = 'Pending';
        fullMockInsuranceApp.externalAppSubstatus = 'Pending';

        const spyLogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);
        const spyLifeRead = jest.spyOn(ipaApiclient, 'readCurrentCasApp');
        spyLifeRead.mockResolvedValue(undefined);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppFromLifeAsync').mockResolvedValue(1);

        await getInsuranceAppSummary(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spyLifeRead).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(200);
    });

    test('Get Insurance App Summary - unknown Insurance App ID', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(undefined);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await getInsuranceAppSummary(req, res);

        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('Get Insurance App Summary - throws error', async () => {
        const reg = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '123';
        fullMockInsuranceApp.sessionToken = '123';

        const spylogger = jest.spyon(logger, 'error');

        const spyRecGet = jest.spyon(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockImplementation(() => {
            throw new Error('Test Error');
        });
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([]);

        await getInsuranceAppSummary(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(500);
    });

    test('Get Insurance App Summary - rate limit reached status', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = fullMockInsuranceApp.insuranceAppId;
        fullMockInsuranceApp.sessionToken = '123';
        fullMockInsuranceApp.externalAppStatus = 'InProgress';
        fullMockInsuranceApp.externalAppSubstatus = 'InProgress';
        fullMockInsuranceApp.recordstate = 'Rate Limit Reached';

        const spyLogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue(fullMockInsuranceApp.segments);
        const spyLifeRead = jest.spyOn(ipaApiclient, 'readCurrentCasApp');
        spyLifeRead.mockResolvedValue(undefined);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppFromLifeAsync').mockResolvedValue(1);

        await getInsuranceAppSummary(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spyLifeRead).not.toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(200);
        expect(fullMockInsuranceApp.resultCode).toBe(appResultCode.RC_MAX_BILL_VERIFY);
        expect(fullMockInsuranceApp.recordState).toBe(APP_STATE_RATE_LIMIT_REACHED);
    });


       submitInsuranceApplication


    test('submitInsuranceApplication - No Session ID', async () => {
        const mockHeadersNoSession = {
             'X-CORRELATION-ID': correlationId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-INSURANCE-F0RM-ID':'6b052331-cf66-46b7-8424-89219b123fb4',
        };

        const req: MicroserviceRequest = {
            correlationId: mockHeadersNoSession['X-CORRELATION-ID'],
            header: jest.fn((key) => mockHeadersNoSession[key]),
            query: {},
            params: {},
            body: {},
        } as unknown as MicroserviceRequest;

        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');

        await submitInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Session ID not specified'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - App Not Found', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');
        jest.spyOn(insuranceAppRepo,

        await submitInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('could not find insurance app'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - Invalid Session ID', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = 'xyz';
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await submitInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid Session ID for application'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - App Expired', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        jest.spyon(responseBuilder, 'NotFound');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_EXPIRED;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppStateAsync').mockResolvedValue(1):

        await submitInsuranceApplication(req, rsp);

        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - App Not Completed', async (() => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = false;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await submitInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Cannot submit Insurance Application'),
            expect.anything()
        };
        expect(responseBuilderwithAppResult.BadRequest).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - App Not In Progress', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnLogger = jest.spyon(logger, 'warn');
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest'):
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_CANCELED;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await submitInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Cannot submit Insurance Application'),
            expect.anything()
        };
        expect(responseBuilderwithAppResult.BadRequest).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - Success', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);
        jest.spyOn(ipaApiclient, 'updateApplicantSignedTimestamp').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        });
        jest.spyOn(ipaApiclient, 'submitApplication').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        });
        await submitInsuranceApplication(req, rsp);

        expect(responseBuilder.Ok).toHaveBeenCalled();
    });

    test('submitInsuranceApplication - Captcha Failed', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        mockCheckCaptcha.mockResolvedValue(rsp);

        const spySubmit = jest.spyOn(ipaApiclient, 'submitApplication');

        await submitInsuranceApplication(req, rsp);

        expect(mockCheckCaptcha).toHaveBeenCalledwith(
            correlationId,
            req.
            rsp,
            AppExperience.DIRECT_TO_CONSUMER,
            'submit',
            expect.any(InsuranceApplication),
            expect.anything()
        };
        expect(spySubmit).not.toHaveBeenCalled();
    });

    test('submitInsuranceApplication - Captcha Passes', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);
        jest.spyOn(ipaApiclient, 'updateApplicantSignedTimestamp').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        });
        jest.spyOn(ipaApiclient, 'submitApplication').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        });
        mockCheckCaptcha.mockResolvedValue(undefined);

        await submitInsuranceApplication(req, rsp);

        expect(mockCheckCaptcha).toHaveBeenCalledwith(
            correlationId,
            req.
            rsp,
            AppExperience.DIRECT_TO_CONSUMER,
            'submit',
            expect.any(InsuranceApplication),
            expect.anything()
        };
        expect(responseBuilder.Ok).toHaveBeenCalled():
    });


       cancelInsuranceApplication


    test('cancelInsuranceApplication - No Session ID', async () => {
        const mockHeadersNoSession = {
            'X-CORRELATION-ID': correlationId,
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-INSURANCE-F0RM-ID': '6b052331-cf66-46b7-8424-89219b123fb4',
        };

        const req: MicroserviceRequest = {
            correlationId: mockHeadersNoSession['X-CORRELATION-ID'],
            header: jest.fn((key) => mockHeadersNoSession[key]),
            query: {},
            params: {,
            body: {}.
        } as unknown as MicroserviceRequest;

        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');

        await cancelInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Session ID not specified'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('cancelInsuranceApplication - App Not Found', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');
jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValueOnce(undefined):

        await cancelInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('could not find insurance app'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('cancelInsuranceApplication - Invalid Session ID', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyon(responseBuilder, 'NotFound');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = 'xyz':
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid Session ID for application'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('cancelInsuranceApplication - App Expired', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        jest.spyon(responseBuilder, 'NotFound');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_EXPIRED;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppstateAsync').mockResolvedValue(1);

        await cancelInsuranceApplication(req, rsp);

        expect(responseBuilder.NotFound).toHaveBeenCalled();
    });

    test('cancelInsuranceApplication - App Not In Progress', async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest'):
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_CANCELED;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Cannot cancel Insurance Application'),
            expect.anything()
        };
        expect(responseBuilderwithAppResult.BadRequest).toHaveBeenCalled();
    });

    test('cancelInsuranceApplication - Success', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(iApp.resultCode).toBe(appResultCode.RC_USER_CANCELED);
        expect(responseBuilder.Ok).toHaveBeenCalled():
    });

test('cancelInsuranceApplication - Success - update CAs when reason is "No-Rx-Permission"',async () => {
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        req.query.reason = 'No-Rx-Permission';

const updatePermissionsForCancelMock = jest.spyOn(ipaApiclient, 'updatePermissionsForCancelApp');
        updatePermissionsForCancelMock.mockResolvedValue({});

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(updatePermissionsForCancelMock).toHaveBeenCalled();
        expect(iApp.resultCode).toBe(appResultCode.RC_NO_RX_PERMISSION);
        expect(responseBuilder.Ok).toHaveBeenCalled();
    });

test('cancelInsuranceApplication - Success - update CAs when reason is "no-consent"', async
        const req = mockRequestwithSession();
        const rsp = mockResponse();

        req.query.reason = 'no-consent';

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(iApp.resultCode).toBe(appResultCode.RC_NO_CONSENT);
        expect(responseBuilder.Ok).toHaveBeenCalled():
    });

test('cancelInsuranceApplication - Success - update CAs when reason is "system-unavailable"', async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        req.query.reason = 'system-unavailable';

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(iApp.resultCode).toBe(appResultCode.RC_SYSTEM_UNAVAILABLE);
        expect(responseBuilder.Ok).toHaveBeenCalled():
    });

test('cancelInsuranceApplication - Success - update CAs when reason is "user-voided"',async () => {
        const re = mockRequestwithSession();
        const rsp = mockResponse();

        req.query.reason = 'user-voided';

        const abandonAppMock = jest.spyOn(ipaApiclient, 'abandonApp');
        abandonAppMock.mockResolvedValue():

        jest.spyon(responseBuilder, 'ok');
        const iApp = new InsuranceApplication();
        iApp.sessionToken = sessionId;
        iApp.recordState = APP_STATE_IN_PROGRESS;
        iApp.complete = true;
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(iApp);

        await cancelInsuranceApplication(req, rsp);

        expect(abandonAppMock).toHaveBeenCalled();
        expect(iApp.resultCode).toBe(appResultCode.RC_USER_VOIDED);
        expect(responseBuilder.Ok).toHaveBeenCalled():
    });
});
