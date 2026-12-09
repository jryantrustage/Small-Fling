import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import { logger } from 'cmfg-dlx-common';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common'
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { insuranceAppRepo } from '. ../../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { appResultCode } from '../../models/AppResult.js';
import type { CasUpdateResult } from '../../models/CasUpdateResult.js';
import { responseBuilderwithAppResult } from '../../utils/ResponseBuilderwithAppResult.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import type { getRequestContext as GetRequestContext } from '../../utils/AgentApputils.js';

const agentApputils = { getRequestContext: jest.fn() as jest.MockedFunction<typeof GetRequestContext> };
jest.unstable_mockModule('../../utils/AgentApputils.js',() => ({
getRequestContext: (...args: Parameters<typeof GetRequestContext>) => agentApputils.getRequestContext(...args),
}));

const { agentAppController } = await import('../AgentAppController.js');

describe('AgentAppController Navigation Request Test Cases', () => {
    dotenv.config({ quiet: true });

    beforeEach(() => {
        jest.clearAllMocks();
        jest.spyOn(agentApputils, 'getRequestContext').mockResolvedValue({
            agentId: 12345'',
            tenantId: '12341234-1234-1234-1234-123412341234',
            Schema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
            orgContractNumber: 'TRUSTAGE',
        } as any);
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
            id: '12341234-1234-1234-1234-123412341234',
            tenantSchema: 'TTRUSTAGE',
            contractNumber: 'TRUSTAGE',
        } as unknown as Tenant);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockImplementation();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest => {
        const headers = {
            'X-C0RRELATI0N-ID': 'c2c14462-3f8e-4243-8462-a06f3c7863f5',
            'X-TENANT-ID' :'12341234-1234-1234-1234-123412341234',
        };
        return
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: { agent: '12345' },
            params: {},
            body: {},.
        } as unknown as MicroserviceRequest;
    };

    // AA apps: no sessionToken; include org contract number and agent ID to pass
    // org-authorization and license-authorization checks in the orchestrator
    const AA_APP_DATA_VALUES = JSON.stringify([
        { fieldCode: 'FIELD-START-APP-PARTNER-CONTRACT-NUMBER', Value: 'TRUSTAGE' ,
         { fieldCode: 'FIELD-START-APP-AGENT-ID', Value: '12345' },
    ]};


       SEGMENT-AUTHORIZATION


test('SEGMENT-AUTHORIZATION submit - vendor unavailable no longer returns 400', async () =>
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-AUTHORIZATION', value: 'save' }],
        };

        const mockAuthApp = new InsuranceApplication();
        mockAuthApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockAuthApp.complete = false;
        mockAuthApp.recordstate = 'In Progress';
        mockAuthApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockAuthApp.insuranceAppDataValues = AA_APP_DATA_VALUES;
        mockAuthApp.traversalSequence = ['(1,1)'];

        const mockAuthSegment = new InsuranceSegment();
        mockAuthSegment.sectionNumber = 1;
        mockAuthSegment.segmentNumber = 1;
        mockAuthSegment.segmentCode = 'SEGMENT-AUTHORIZATION';
        mockAuthSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-AUTHORIZATION',
        });
        mockAuthApp.segments = [mockAuthSegment];

jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockAuthApp):
jest.spyOn(insuranceSegmentRepo,'getSegmentsForInsuranceAsync').mockResolvedValue([mockAuthSegment]);
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
jest.spyOn(ipaApiclient, 'getVoiceVendorstatus').mockResolvedValue({ healthy: false, body: undefined );
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        await agentAppController.updateAgentApp(req, res);

        // Vendor unavailable no longer short-circuits with a 400 BadRequest
        expect(spyBadRequest).not.toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_VENDOR_UNAVAILABLE,
            }]
        };
    });

test('SEGMENT-AUTHORIZATION submit - missing VoiceSignatureCallbackStatus returns 400 withRC_VOICE_RECORDING_NOT_FOUND', async()=> {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-AUTHORIZATION', Value: 'save' }],
        };

        const mockAuthApp = new InsuranceApplication();
        mockAuthApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockAuthApp.complete = false;
        mockAuthApp.recordstate = 'In Progress';
        mockAuthApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockAuthApp.insuranceAppDataValues = AA_APP_DATA_VALUES;
        mockAuthApp.traversalSequence = ['(1,1)'];

        const mockAuthSegment = new InsuranceSegment();
        mockAuthSegment.sectionNumber = 1;
        mockAuthSegment.segmentNumber = 1;
        mockAuthSegment.SegmentCode = 'SEGMENT-AUTHORIZATION';
        mockAuthSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-AUTHORIZATION',
        });
        mockAuthApp.segments = [mockAuthSegment];

jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockAuthApp):
jest.spyon(insuranceSegmentRepo,'getSegmentsForInsuranceAsync').mockResolvedValue([mockAuthSegment]);
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');

        await agentAppController.updateAgentApp(req, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('VoicesignatureCallbackstatus undefined or empty'),
            expect.anything()
        };
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        };
    });

test('SEGMENT-AUTHORIZATION submit - valid VoiceSignatureCallbackStatus proceeds normally',async () => {
        const re = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [
                 { fieldCode: 'FIELD-SUBMIT-AUTHORIZATION', Value: 'save' },
                 「 fieldCode: 'FIELD-AUTH-CALLBACK-STATUS', Value: 'VoiceRecordingComplete' ,
            ],
        };

        const mockAuthApp = new InsuranceApplication();
        mockAuthApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockAuthApp.complete = false;
        mockAuthApp.recordstate = 'In Progress';
        mockAuthApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockAuthApp.insuranceAppDataValues = JSON.stringify([
             :.JSON.parSe(AA_APP_DATA_VALUES),
             { fieldCode: 'FIELD-AUTH-CALLBACK-STATUS', Value: 'VoiceRecordingComplete' },
        ]];
        mockAuthApp.traversalSequence = ['(1,1)'];

        const mockAuthSegment = new InsuranceSegment();
        mockAuthSegment.sectionNumber = 1;
        mockAuthSegment.segmentNumber = 1;
        mockAuthSegment.segmentCode = 'SEGMENT-AUTHORIZATION';
        mockAuthSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-AUTHORIZATION',
        });
        mockAuthApp.segments = [mockAuthSegment];

jest.spyOn(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockAuthApp):
jest.spyon(insuranceSegmentRepo,'getSegmentsForInsuranceAsync').mockResolvedValue([mockAuthSegment]);
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        jest.spyOn(ipaApiclient, 'updatePermissions').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
        } as CasUpdateResult);
        jest.spyOn(ipaApiclient, 'updateTermsAndConditions').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
        } as CasUpdateResult);

        await agentAppController.updateAgentApp(req, res);

        // Should not return a 400 error - should proceed past the authorization check
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');
        expect(spyBadRequest).not.toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        };
    });

    test('SEGMENT-AUTHORIZATION submit - calls updatePermissions and updateTermsAndConditions
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [
                { fieldCode: 'FIELD-SUBMIT-AUTHORIZATION', Value: 'save' },
                { fieldCode: 'FIELD-AUTH-CALLBACK-STATUS', Value: 'VoiceRecordingComplete' },
                  fieldCode: 'FIELD-PRESCRIPTION-PERMISSION', value: 'true' },
                  fieldCode: 'FIELD-ELECTRONIC-TERMS-DOCUMENTS-CONSENT', Value: 'true' ,
                 fieldCode: 'FIELD-ELECTRONIC-TERMS-AUTHORIZATION', Value: 'true' },
            ],
        };

        const mockAuthApp = new InsuranceApplication();
        mockAuthApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockAuthApp.complete = false;
        mockAuthApp.recordstate = 'In Progress';
        mockAuthApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockAuthApp.insuranceAppDataValues = JSON.stringify([
               .JSON.parse(AA_APP_DATA_VALUES),
            { fieldCode: 'FIELD-AUTH-CALLBACK-STATUS',, value: 'VoiceRecordingComplete' },
        ]];
        mockAuthApp.traversalSequence = ['(1,1)'];

        const mockAuthSegment = new InsuranceSegment();
        mockAuthSegment.sectionNumber = 1;
        mockAuthSegment.segmentNumber = 1;
        mockAuthSegment.segmentCode = 'SEGMENT-AUTHORIZATION';
        mockAuthSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-AUTHORIZATION',
        });
        mockAuthApp.segments = [mockAuthSegment];

jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockAuthApp):
jest.spyon(insuranceSegmentRepo,'getSegmentsForInsuranceAsync').mockResolvedValue([mockAuthSegment]);
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1):
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
        as CasUpdateResult);
const spyUpdateTermsAndConditions = jest.spyOn(ipaApiclient, 'updateTermsAndConditions').mockResolvedValue({
            appResultCode: appResultCode.RC_SUCCESS,
        } as CasUpdateResult);

        await agentAppController.updateAgentApp(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalledTimes(1);
        expect(spyUpdateTermsAndConditions).toHaveBeenCalledTimes(1);
    });
});
