import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { AppExperience } from '../../models/AppExperience.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { VoiceSessionEventType } from '../../models/voice/UpdateVoiceSessionCallbackRequest.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { dlxTenantApiclient } from '. ../../utils/DlxTenantApiclient.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { insuranceApputils } from '../../utils/InsuranceApputils.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { progressupdater } from '../../utils/progress/ProgressUpdater.js';
import { insuranceAppservice } from '../../services/InsuranceAppservice.js';

// segmentNavigator exposes arrow-function class properties, so the module is
I/ mocked rather than spying on the prototype.
const mockNavSettings: { value: any } = { value: undefined ;
jest.unstable_mockModule('../../utils/navigation/SegmentNavigator.js', () => ({
    segmentNavigator: jest.fn().mockImplementation(() => (
        getNavSettingsForCurrentSegment: () => mockNavSettings.value,
    }}],
}));

const { readInsuranceApp } = await import('../Applicationorchestrator.js');

COnst ORG_CONTRACT = 'ORG12345';
const AGENT_ID = 'agent-1';
COnst VOICE_SEGMENT_CODE = 'SEGMENT-VOICE-SIGNATURE';

describe('Applicationorchestrator - agent-assisted voice signature resume', () => {
    let forcedFlag: string | undefined;

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest =>
        [{
            correlationId: 'corr-1',
            header: jest.fn(() => undefined),
            query: {},
            params: {},
            body: {}.
        ) as unknown as MicroserviceRequest;

    const buildDataValues = (overrides: Record<string, string | undefined> = {}): string => {
        const values: Record<string, string | undefined> = {
            [dfi.ApplicationExperience]:'AA',
            [dfi.StartAppPartnerContractNumber]: ORG_CONTRACT,
            [dfi.StartAppAgentId]: AGENT_ID,
              ..overrides,
        };

        return JSON.stringify(
            Object.entries(values)
                 .filter(([, valuel) => value !== undefined)
                .map(([fieldCode, value]) => ({ fieldCode, value }))
        };
    };

    /l A segment whose parsed JSON identifies it as the voice signature segment.
    const buildVoiceSegment = () =>
        [{
            sectionNumber: 2,
            segmentNumber: 1,
            segmentCode: VOICE_SEGMENT_CODE,
            segmentJSON: JSON.stringify(
                segmentCode: VOICE_SEGMENT_CODE,
                sectionNumber: 2,
                segmentNumber: 1,
            }],
          as any;

    const buildordinarySegment = () =>
        [{
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-APPLICANT-INFO',
            segmentJSON: JSON.stringify(
                segmentCode: 'SEGMENT-APPLICANT-INFO',
                sectionNumber: 1,
                segmentNumber: 1,
            }],
        ) as any;

const buildInsuranceApp = (overrides: Partial<InsuranceApplication> = {): InsuranceApplication => {
        const app = new InsuranceApplication();
        app.insuranceAppId = 'app-1';
        app.sessionToken = undefined;
        app.recordstate = 'In Progress';
        app.externalAppstatus = 'Draft';
        app.externalAppSubstatus = 'Draft';
        app.externalUnderwritingstatus = 'Incomplete';
        app.insuranceForm = { formId: 'form-1', formName: 'Form', formVersion: '1' } as any;
app.progressJsoN = JSON.stringify({ currentSection: 1, currentSegment: 1, progressItemList: [] });
        app.insuranceAppDataValues = buildDataValues();
        app.segments = [buildordinarySegment(), buildVoiceSegment()];
        app.traversalsequence = ['(1,1)','(2,1)'];
        return Object.assign(app, overrides);
    };

    const buildLogData = (redirectId?: string) => ({
        correlationId: 'corr-1',
        tenantId: 'tenant-1',
        insuranceAppId: 'app-1',
        Schema: 'TTEST',
        agentId: AGENT_ID,
        orgContractNumber: ORG_CONTRACT,
        redirectId,
    });

    const runRead = async (insuranceApp: InsuranceApplication, redirectId?: string) => {
        const res = mockResponse();
jest.spyOn(insuranceAppRepo,'getInsuranceAppInfoFromRedirectAsync').mockResolvedValue(insuranceApp):
jest.spyOn(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(insuranceApp);
        jest.spyon(insuranceSegmentRepo,

        await readInsuranceApp(
            mockRequest(),
            res,
            AppExperience.AGENT_ASSISTED,
            'readInsuranceApp',
            buildLogData(redirectId) as any
        };

        return res;
    };

    // segmentNavigator is mocked to return mockNavSettings.value directly, and the orchestrator
// mutates that same object's nextSegment in place when it overrides navigation, so asserting
    // against it proves the actual navigation outcome rather than only a side-effect call.
    const expectNextSegmentCode = (segmentCode: string): void => {
        expect(mockNavSettings.value.nextSegment.segmentCode).toBe(segmentCode);
    };

    beforeEach(() => {
        forcedFlag = process.env.FORCE_VSIG_ON_AGENT_RESUME;
        process.env.FORCE_VSIG_ON_AGENT_RESUME = 'true';

        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
            id: 'tenant-1',
            tenantSchema: 'TTEST',
        } as any);
        jest.spyOn(insuranceAppUtils, 'isAppExpired').mockReturnValue(false);
jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValue(undefined asany);
jest.spyOn(insuranceAppUtils, 'setDataFieldsInResponseSegment').mockImplementation(() => undefined);
jest.spyOn(insuranceApputils, 'filterDisplayProgressItems').mockImplementation(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValue(undefined as any);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentAsync').mockResolvedValue(1 asany):
jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1 asany):
jest.spyon(insuranceAppService,'clearSegmentsAfterAuthSection').mockResolvedValue(undefined as any);
        jest.spyOn(ipaApiclient, 'startVoiceSession').mockResolvedValue(undefined as any);
        jest.spyOn(ipaApiclient, 'getVoiceSession').mockResolvedValue(undefined as any);
jest.spyOn(ipaApiclient, 'getVoiceVendorstatus').mockResolvedValue( healthy: true } asany):
        jest.spyOn(ipaApiclient, 'readCurrentCasApp').mockResolvedValue(1 as any);

        jest.spyon(progressUpdater, 'updateProgress').mockResolvedValue({
            currentSection: 1,
            currentSegment: 1,
            progressItemList: [],
        as any);

        mockNavSettings.value = {
            forwardEnabled: true,
            backEnabled: true,
            traversalSequence:['(1,1)'],
            nextSegment: {
                SegmentCode: 'SEGMENT-APPLICANT-INFO',
                sectionNumber: 1,
                segmentNumber: 1,
                fieldGroups: [],
            },
        };
    });
    afterEach(() => {
        if (forcedFlag === undefined){
            delete process.env.FORCE_VSIG_ON_AGENT_RESUME;
        else{
            process.env.FORCE_VSIG_ON_AGENT_RESUME = forcedFlag;
        }
        jest.restoreAllMocks();
    });

    describe('when the resume override feature flag is disabled', () => {
        test('resumes normal navigation without regenerating a voice session', async () => {
            process.env.FORCE_VSIG_ON_AGENT_RESUME = 'false';
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                     [dfi.VoiceSignatureID]: 'voice-1',
[dfi.voicesignatureCallbackstatus]:VoiceSessionEventType.VoiceRecordingComplete,
                }},
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('when the stored application experience is direct to consumer', () => {
        test('does not force the voice signature segment', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                     [dfi.ApplicationExperience]: 'DTc',
                     [dfi.VoiceSignatureID]: 'voice-1',
                }},
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled():
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('on a refresh with no redirect id', () => {
        test('regenerates the voice session when a session is already active', async () =>
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: 'voice-1' }),
            as any);

            await runRead(app);

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE):
        });

        test('leaves navigation alone when no voice session exists', async () => {
            const app = buildInsuranceApp();

            await runRead(app);

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('on an agent resume via redirect', () => {
        test('starts a fresh recording when the prior recording completed', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues(
                     [dfi.VoiceSignatureID]: 'voice-1',
[dfi.voicesignatureCallbackstatus]:VoiceSessionEventType.VoiceRecordingComplete,
                }},
            as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expect(insuranceAppService.clearSegmentsAfterAuthSection).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('starts a fresh recording when document signatures had completed', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues(
                     [dfi.VoiceSignatureID]: 'voice-1',
                     [dfi.voicesignatureCallbackstatus]:
                }},
            as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('starts a fresh recording when the prior recording was incomplete', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues(
                     [dfi.VoicesignatureID]: 'voice-1',
                     [dfi.VoiceSignatureCallbackStatus]: 'IN_PROGRESS',
                }},
            as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

test('falls back to the authorization status when no callback status is stored', async
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                     [dfi.VoiceSignatureID]: 'voice-1',
                     [dfi.VoiceSignatureStatus]: VoiceSessionEventType.VoiceRecordingComplete,
                }},
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

test('resumes normally when the application never reached the voice segment', async ()
            const app = buildInsuranceApp();

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled():
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for a canceled application', async () => {
            const app = buildInsuranceApp({
                recordstate: 'Canceled',
                insuranceAppDataValues: buildDataValues({ [dfi.VoicesignatureID]: 'voice-1' }),
            as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for a submitted application', async () => {
            const app = buildInsuranceApp({
                recordstate: 'Submitted',
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: 'voice-1' ),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled():
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for an expired application', async () => {
            const app = buildInsuranceApp(
                recordstate: 'Expired',
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: 'voice-1' }),
            as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled():
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

test('does not override navigation when the form has no voice signature segment', async
            const app = buildInsuranceApp({
                segments: [buildordinarySegment()],
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: 'voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

test('locates the voice segment when it is identified as the authorization segment', async () =>
            const authSegment = {
                sectionNumber: 2,
                segmentNumber: 1,
                SegmentCode: 'SEGMENT-AUTHORIZATION',
                segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-AUTHORIZATION' }),
            } as any;
            const app = buildInsuranceApp({
                segments: [buildordinarySegment(), authSegment],
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: 'voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiclient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode('SEGMENT-AUTHORIZATION');
        });

test('returns a service outage response when the voice session cannot be regenerated',async ()=> {
jest.spyOn(ipaApiclient, 'startVoiceSession').mockRejectedValue(new Error('recording service down'));
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                     [dfi.VoiceSignatureID]: 'voice-1',
[dfi.voicesignatureCallbackstatus]:VoiceSessionEventType.VoiceRecordingComplete,
                }},
            as any);

            const res = await runRead(app, 'redirect-1');

            expect(res.status).toHaveBeenCalledwith(400);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });
    });
});
