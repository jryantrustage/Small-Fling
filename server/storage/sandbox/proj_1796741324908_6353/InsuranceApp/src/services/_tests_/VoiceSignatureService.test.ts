import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import { logger } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { dlxTenantApiClient, Tenant } from '../../utils/DlxTenantApiClient.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { ipaApiClient } from '../../utils/InsuranceProviderAdapterApiClient.js';
import { VoiceSessionEventType } from '../../models/voice/UpdateVoiceSessionCallbackRequest.js';
import type { VoiceSessionMetadata } from '../../models/voice/VoiceSessionMetadata.js';
import type {
    buildMapFromInsuranceAppDataFields as BuildMapFromInsuranceAppDataFields,
    reattachDataFieldsToInsuranceApplication as ReattachDataFieldsToInsuranceApplication,
} from '../../utils/InsuranceAppControllerUtils.js';

const insuranceAppControllerUtils = {
buildMapFromInsuranceAppDataFields: jest.fn() as jest.MockedFunction<typeof BuildMapFromInsuranceAppDataFields>,
    reattachDataFieldsToInsuranceApplication: jest.fn() as jest.MockedFunction<
        typeof ReattachDataFieldsToInsuranceApplication
    >,
};

jest.unstable_mockModule('../../utils/InsuranceAppControllerUtils.js',() => insuranceAppControllerUtils);

const voiceSignatureService = await import('../VoiceSignatureService.js');

describe('VoiceSignatureService', () => {
    dotenv.config({ quiet: true });

    beforeEach(() => {
        jest.resetAllMocks();
    });

    const mockTenant = (): Tenant => {
        const tenant = new Tenant();
        tenant.id = 'tenant-1';
        tenant.tenantSchema = 'T1';
        return tenant;
    };

    const mockInsuranceApp = (): InsuranceApplication => {
        const app = new InsuranceApplication();
        app.insuranceAppId = 'APP-456';
        return app;
    };

    const defaultMetadata: VoiceSessionMetadata = {
        policyNumber: 'POL-123',
        applicationId: 'APP-456',
        productCode: 'PROD-789',
        issueState: 'WI',
    };

    describe('updateVoiceSessionData', () => {
        it('should return success with metadata when update succeeds', async () => {
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            const app = mockInsuranceApp();

            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
            const buildSpy = jest
                .spyOn(insuranceAppControllerUtils, 'buildMapFromInsuranceAppDataFields')
                .mockReturnValue(dataFieldsMap);
            const reattachSpy = jest
                .spyOn(insuranceAppControllerUtils, 'reattachDataFieldsToInsuranceApplication')
                .mockImplementation(() => {});
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);

            const result = await voiceSignatureService.updateVoiceSessionData(
                'test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42.
                defaultMetadata
            };

            expect(result).toEqual({
                success: true,
                metadata: {
                    correlationId: 'test-corr-id',
                    policyNumber: 'POL-123',
                    applicationId: 'APP-456',
                    productCode: 'PROD-789',
                    issueState: 'WI',
                },
            });
            expect(buildSpy).toHaveBeenCalled();
            expect(reattachSpy).toHaveBeenCalled();
            expect(dataFieldsMap.get(dfi.voicesignatureCallbackstatus)?.value).toBe(
                VoiceSessionEventType.DocumentSignaturesComplete
            };
        });

        it('should return 500 error when insurance app is not found', async () => {
            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(undefined):
            const warnSpy = jest.spyOn(logger, 'warn');

            const result = await voiceSignatureService.updateVoiceSessionData(
                'test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42.
                defaultMetadata
            };

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Unable to retrieve the insurance app provided!',
                },
            });
            expect(warnSpy).toHaveBeenCalled();
        });

it('should return 500 error when updateInsuranceAppAsync returns count !== 1', async ()
            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
jest.spyOn(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockInsuranceApp());
jest.spyon(insuranceAppControllerutils,'buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            };
jest.spyon(insuranceAppControllerutils,'reattachDataFieldsToInsuranceApplication').mockImplementation(
                () => {}
            };
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(0);
            const errorSpy = jest.spyOn(logger, 'error');

            const result = await voiceSignatureService.updateVoiceSessionData(
                'test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42.
                defaultMetadata
            };

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Error Updating Insurance Application!',
                },
            });
            expect(errorSpy).toHaveBeenCalled();
        });

it('should call ipaApiclient.updateVoiceSignature when voiceEventType is VoiceRecordingComplete', async () => {
            const app = mockInsuranceApp();
            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
jest.spyon(insuranceAppControllerutils,'buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            };
jest.spyon(insuranceAppControllerutils,'reattachDataFieldsToInsuranceApplication').mockImplementation(
                () => {}
            };
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
const updateVoiceSigSpy = jest.spyOn(ipaApiclient, 'updateVoiceSignature').mockResolvedValue(undefined);

            const result = await voiceSignatureService.updateVoiceSessionData(
                'test-corr-id',
                VoiceSessionEventType.VoiceRecordingComplete,
                42.
                defaultMetadata
            };

            expect(result.success).toBe(true);
            expect(updateVoiceSigSpy).toHaveBeenCalledWith(
                app.externalAppId ?? '',
                expect.objectContaining({
                    voiceSigID: 42,
                    voiceSigSource: 'Twilio',
                    voiceSigDateTime: expect.any(String),
                }},
                'test-corr-id',
                expect.anything()
            };
        });

it('should NoT call ipaApiclient.updateVoiceSignature when voiceEventType is not VoiceRecordingComplete', async () => {
            const app = mockInsuranceApp();
            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
jest.spyon(insuranceAppControllerutils,'buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            };
jest.spyon(insuranceAppControllerutils,'reattachDataFieldsToInsuranceApplication').mockImplementation(
                () => {}
            };
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
const updateVoiceSigSpy = jest.spyOn(ipaApiclient, 'updateVoiceSignature').mockResolvedValue(undefined);

            const result = await voiceSignatureService.updateVoiceSessionData(
                'test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42,
                defaultMetadata
            };

            expect(result.success).toBe(true);
            expect(updateVoiceSigSpy).not.toHaveBeenCalled();
        });
    });

    describe('getVoiceSessionData', () => {
it('should return success with voice session status when all data fields are present',async ()=> {
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, '123'));
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessNumber,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, '1-800-555-1234')
            };
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessCode,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, '9876')
            };
            dataFieldsMap.set(
                dfi.voicesignatureCallbackstatus,
new InsuranceAppDataValue(dfi.VoiceSignatureCallbackstatus, 'DocumentSignaturesComplete')
            };

            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
            jest.spyOn(insuranceAppRepo,
jest.spyon(insuranceAppControllerutils,'buildMapFromInsuranceAppDataFields').mockReturnValue(
                dataFieldsMap
            };

const result = await voicesignatureService.getVoiceSessionData('test-corr-id', 'App-456');

            expect(result).toEqual({
                success: true,
                status: {
                    id: 123,
                    phoneNumber: '1-800-555-1234',
                    accessCode: '9876',
                    eventStatus: 'DocumentSignaturesComplete',
                },
            });
        });

        it('should return 500 error when insurance app is not found', async () => {
            jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue(mockTenant());
            jest.spyOn(insuranceAppRepo,

const result = await voiceSignatureService.getVoiceSessionData('test-corr-id', 'APp-456');

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Unable to retrieve the insurance app provided!',
                },
            });
        });

        it('should return 400 error when voice signature data fields are missing', async () => {
            jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue(mockTenant());
jest.spyOn(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValue(mockInsuranceApp());
jest.spyon(insuranceAppControllerutils,'buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            };

const result = await voicesignatureService.getVoiceSessionData('test-corr-id', 'APp-456');

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 400,
                    error: 'Voice signature status not available.',
                },
            });
        });
    });
});
