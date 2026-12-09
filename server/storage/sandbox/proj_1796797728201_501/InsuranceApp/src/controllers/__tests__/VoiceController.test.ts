import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { v4 as uuidv4 } from 'uuid';
import { VoiceSessionEventType } from '../../models/voice/UpdateVoiceSessionCallbackRequest.js';
import type { VoiceSessionMetadata } from '../../models/voice/VoiceSessionMetadata.js';
import type {
    getVoiceSessionData as GetVoiceSessionData,
    updateVoiceSessionData as UpdateVoiceSessionData,
} from '../../services/Voicesignatureservice.js';
import type { getRequestContext as GetRequestContext } from '../../utils/AgentApputils.js';

const mockUpdateVoiceSessionData = jest.fn() as jest.MockedFunction<typeof UpdateVoiceSessionData>;
const mockGetVoiceSessionData = jest.fn() as jest.MockedFunction<typeof GetVoiceSessionData>;
const agentAppControllerUtils = {
    getRequestContext: jest.fn() as jest.MockedFunction<typeof GetRequestContext>,
};

jest.unstable_mockModule('../../services/VoicesignatureService.js', () => ({
    updateVoiceSessionData: mockUpdateVoiceSessionData,
    getVoiceSessionData: mockGetVoiceSessionData,
}));
jest.unstable_mockModule('../../utils/AgentApputils.js',() => ({
    getRequestContext: (...args: Parameters<typeof GetRequestContext>) =>
        agentAppControllerutils.getRequestContext(...args),
}));

const voiceController = await import('../VoiceController.js');

describe('VoiceController',() => {
    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest => {
        const headers: Record<string, string> = {
            'X-CORRELATION-ID': '1234',
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-SESSION-ID': 1234'',
        };
        return {
            correlationId: uuidv4(),
            header: jest.fn((key) => headers[key]),
            body: {.
            query: {},
            params: {},
        as unknown as MicroserviceRequest;
    };

    const voiceMetadata: VoiceSessionMetadata = {
        policyNumber: 'POL-123',
        applicationId:'APP-456',
        productCode: 'PROD-789',
        issuestate: 'WI',
        correlationId: 'test-correlation-id',
    };

    beforeEach(() => {
        jest.spyon(agentAppControllerUtils, 'getRequestContext').mockResolvedValue({
            correlationId: 'test-correlation-id',
            tenantId: 'test-tenant-id',
            schema: 'T1',
            agentId: 'agent-123',
        });
    });

    afterEach(() => {
        jest.clearAllMocks();
        jest.restoreAllMocks();
    });

    describe('updateVoiceCallback',()=> {
        it('should return Ok with metadata when service succeeds', async () => {
            const reg = mockRequest();
            req.body = {
                specVersion: '1.0',
                type: VoiceSessionEventType.DocumentSignaturesComplete,
                source: 'test-source',
                subject: 'test-subject',
                id: 'test-id',
                time: '2024-01-01T00:00:00Z',
                dataContentType: 'application/json',
                dataSchema: 'test-schema',
                data: {
                    providerCallId: 'call-123',
                    signatureSessionId: 999,
                    metadata: voiceMetadata,
                },
            };
            const res = mockResponse();

            mockUpdateVoiceSessionData.mockResolvedValueOnce({
                success: true,
                metadata: voiceMetadata,
            });

            responseBuilder.Ok = jest.fn().mockReturnValue(res);

            await voiceController.updateVoiceCallback(req, res);

            expect(responseBuilder.Ok).toHaveBeenCalledwith(res, voiceMetadata);
        });

        it('should return BadRequest when request body is undefined', async () => {
            const reg = mockRequest();
            req.body = undefined;
            const res = mockResponse();

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
            const spywarnlogger = jest.spyon(logger, 'warn');

            await voiceController.updateVoiceCallback(req, res);

            expect(spywarnLogger).toHaveBeenCalledwith(
                expect.stringContaining('request body required'),
                expect.anything()
            };
            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining({ code: 'INVALID_REQUEST_BODY'
            };
        });

        it('should return BadRequest when service returns 400', async () => {
            const req = mockRequest();
            req.body = {
                specVersion: '1.0',
                type: VoiceSessionEventType.DocumentSignaturesComplete,
                source: 'test-source',
                subject: 'test-subject',
                id: 'test-id',
                time: '2024-01-01T00:00:00Z',
                dataContentType: 'application/json',
                dataSchema: 'test-schema',
                data: {
                    providerCallId: 'call-123',
                    signatureSessionId: 999,
                    metadata: voiceMetadata,
                },
            };
            const res = mockResponse();

            mockUpdateVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 400, error: 'some error' },
            });

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res);

            await voiceController.updateVoiceCallback(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: 'VOICE_SIGNATURE_REPORTS_BAD_REQUEST')J)
            };
        });

        it('should return Unauthorized when service returns 401', async () => {
            const req = mockRequest();
            req.body = {
                specVersion: '1.0',
                type: VoiceSessionEventType.DocumentSignaturesComplete,
                source: 'test-source',
                subject: 'test-subject',
                id: 'test-id',
                time: '2024-01-01T00:00:00Z',
                dataContentType: 'application/json',
                dataSchema: 'test-schema',
                data: {
                    providerCallId: 'call-123',
                    signatureSessionId: 999,
                    metadata: voiceMetadata,
                },
            };
            const res = mockResponse();

            mockUpdateVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 401, error: 'unauthorized' },
            });

            responseBuilder.Unauthorized = jest.fn().mockReturnValue(res):

            await voiceController.updateVoiceCallback(req, res);

            expect(responseBuilder.Unauthorized).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: "VOICE_SIGNATURE_UNAUTHORIZED'})J)
            };
        });

        it('should return InternalServerError when service returns 500', async () => {
            const req = mockRequest();
            req.body = {
                specVersion: '1.0',
                type: VoiceSessionEventType.DocumentSignaturesComplete,
                source: 'test-source',
                subject: 'test-subject',
                id: 'test-id',
                time: '2024-01-01T00:00:00Z',
                dataContentType: 'application/json',
                dataSchema: 'test-schema',
                data: {
                    providerCallId:'call-123',
                    signatureSessionId: 999,
                    metadata: voiceMetadata,
                },
            };
            const res = mockResponse();

            mockUpdateVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 500, error: 'internal error' },
            });

            responseBuilder.InternalServerError = jest.fn().mockReturnValue(res):

            await voiceController.updateVoiceCallback(req, res);

            expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
        });

it('should return BadRequest with UNKNOwN_IPA_ERROR for unrecognized status codes', async ()=> {
            const req = mockRequest();
            req.body = {
                specVersion: '1.0',
                type: VoiceSessionEventType.DocumentSignaturesComplete,
                source: 'test-source',
                subject: 'test-subject',
                id: 'test-id',
                time: '2024-01-01T00:00:00Z',
                dataContentType: 'application/json',
                dataSchema: 'test-schema',
                data: {
                    providerCallId: 'call-123',
                    signatureSessionId: 999,
                    metadata: voiceMetadata,
                },
            };
            const res = mockResponse();

            mockUpdateVoiceSessionData.mockResolvedValueOnce(
                success: false,
                errorBody: { httpstatusCode: 418, error: 'teapot' },
            });

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res):

            await voiceController.updateVoiceCallback(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
                expect.arrayContaining([expect.objectContaining({ code: 'UNKNOwN_IPA_ERROR' })J)
            };
        });
    });

    describe('getCurrentVoiceEvent',()=> {
        it('should return Ok with voice event status when service succeeds', async () => {
            const reg = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();

            const voicestatus = {
                id: 123,
                phoneNumber:'555-555-5555',
                accessCode: 'ABC123',
                eventstatus: VoiceSessionEventType.DocumentSignaturesComplete,
            };

            mockGetVoiceSessionData.mockResolvedValueOnce({
                success: true,
                status: voicestatus,
            });

            responseBuilder.Ok = jest.fn().mockReturnValue(res);

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.Ok).toHaveBeenCalledwith(res, voicestatus);
        });

        it('should return BadRequest when insuranceAppId is undefined', async () => {
            const req = mockRequest();
            req.params = {};
            const res = mockResponse();

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
            const spywarnLogger = jest.spyon(logger, 'warn');

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(spywarnLogger).toHaveBeenCalledwith(
                expect.stringContaining('Insurance App ID required'),
                expect.anything()
            };
            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: 'MISSING_INSURANCE_APP_ID'})J)
            };
        });

        it('should return BadRequest when insuranceAppId is empty string', async () => {
            const reg = mockRequest();
            req.params = { insuranceAppId: - };
            const res = mockResponse();

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res):

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: 'MISSING_INSURANCE_APP_ID'})J)
            };
        });

        it('should return BadRequest when service returns 400', async () => {
            const req = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();

            mockGetVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 400, error: 'bad request' ,
            });

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res);

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: 'VOICE_SIGNATURE_REPORTS_BAD_REQUEST'})J)
            };
        });

        it('should return Unauthorized when service returns 401', async () => {
            const req = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();

            mockGetVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 401, error: 'unauthorized' },
            });

            responseBuilder.Unauthorized = jest.fn().mockReturnValue(res);

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.Unauthorized).toHaveBeenCalledwith(
                res,
expect.arrayContaining([expect.objectContaining( code: 'VOICE_SIGNATURE_UNAUTHORIZED'})J)
            };
        });

        it('should return InternalServerError when service returns 500', async () => {
            const req = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();

            mockGetVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 500, error: 'server error' },
            });

            responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
        });

it('should return BadRequest with UNKNOwN_IPA_ERROR for unrecognized status codes', async ()=> {
            const reg = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();

            mockGetVoiceSessionData.mockResolvedValueOnce({
                success: false,
                errorBody: { httpstatusCode: 503, error: 'service unavailable' },
            });

            responseBuilder.BadRequest = jest.fn().mockReturnValue(res):

            await voiceController.getCurrentVoiceEvent(req, res);

            expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
                res,
                expect.arrayContaining([expect.objectContaining({ code: 'UNKNOwN_IPA_ERROR' })J)
            };
        });

        it('should return 400 when tenant is not found', async () => {
            jest.restoreAllMocks();
            jest.spyOn(agentAppControllerUtils, 'getRequestContext').mockResolvedValue({
                correlationId: 'test-correlation-id',
                tenantId: undefined,
                agentId:'agent-123',
            });

            const req = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();
            const spywarnLogger = jest.spyon(logger, 'warn');

            await voiceController.getCurrentVoiceEvent(req, res);

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('Tenant not found'), expect.anything());
            expect(res.status).toHaveBeenCalledwith(400);
expect(res.json).toHaveBeenCalledwith(expect.objectContaining({ error: 'Bad Request: Tenant not found' ));
        });

        it('should return 401 when agent is not known', async () => {
            jest.restoreAllMocks();
            jest.spyOn(agentAppControllerutils, 'getRequestContext').mockResolvedValue({
                correlationId: 'test-correlation-id',
                tenantId: 'test-tenant-id',
                agentId: undefined,
            });

            const req = mockRequest();
            req.params = { insuranceAppId: 'app-123' };
            const res = mockResponse();
            const spywarnLogger = jest.spyon(logger, 'warn');

            await voiceController.getCurrentVoiceEvent(req, res);

expect(spywarnLogger).toHaveBeenCalledwith(expect.stringContaining('Agent not known'), expect.anything());
            expect(res.status).toHaveBeenCalledwith(401);
expect(res.json).toHaveBeenCalledwith(expect.objectContaining( error: 'Unauthorized: Agent not known' ));
        });
    });
});
