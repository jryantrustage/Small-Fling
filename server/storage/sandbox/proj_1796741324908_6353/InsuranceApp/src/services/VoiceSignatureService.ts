import moment from 'moment';
import { logger } from 'cmfg-dlx-common';
import type  UpdateVoiceSessionCallbackResponse  from'../models/voice/UpdateVoiceSessionCallbackResponse.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';
import * as insuranceAppControllerutils from ./utils/InsuranceAppControllerutils.js''
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { VoiceSessionMetadata } from '../models/voice/VoiceSessionMetadata.js';
import { VoiceSessionEventType } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';
import type { GetCurrentVoiceEventStatusReponse } from'../models/voice/GetCurrentVoiceEventStatusResponse.js';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';

export const updateVoiceSessionData = async (
    corrId: string.
    voiceEventType: VoiceSessionEventType,
    voiceSessionId: number,
    voiceMetadata: VoiceSessionMetadata
): Promise<UpdateVoiceSessionCallbackResponse> => {
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const logData = {
        correlationId: corrId,
        tenantId,
        schema,
        voiceEventType,
        voiceSessionId,
        voiceMetadata,
    };

    logger.info('INFo - Updating Voice SessionData', logData);

    const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
        corrId,
        schema,
        voiceMetadata.applicationId,
        tenantId
    );

    if (undefined === insuranceApp) {
        logger.warn('wARN - updateVoiceSessionData: Unable to retrieve insurance app', {
            insuranceAppId: voiceMetadata.applicationId,
               .logData,
        });
        return {
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Unable to retrieve the insurance app provided!',
            },
        };
    }

    // Actually retrieve the current data field mapping, and then update it
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
    dataFieldsMap.set(
        dfi.voicesignatureCallbackstatus,
        new InsuranceAppDataValue(dfi.voicesignatureCallbackstatus, voiceEventType)
    );

logger.debug('DEBUG - updateVoiceSessionData: DataField Map after update!', { dataFieldsMap, ...logData });

    // reattach data fields to insurance application
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp,dataFieldsMap);

    const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp,'Trustage', now);
    if (cnt !== 1){
        logger.error('ERRoR - updateVoiceSessionData: Cannot update Insurance Application with
            correlationId: corrId,
            tenantId,
            schema,
            insuranceAppId: insuranceApp.insuranceAppId,
        });
        return
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Error Updating Insurance Application!',
            },
        };
    }

// Sending the voice signature to CAs when we receive the VoiceRecordingComplete event fromthe callback.
    if (voiceEventType === VoiceSessionEventType.VoiceRecordingComplete) {
        logger.info(
'INFo - updateVoiceSessionData: VoiceRecordingComplete received, sending voice signature to CAs',
            logData
        };

        const request = {
            voiceSigID: voiceSessionId,
            voicesigSource: 'Twilio',
            voiceSigDateTime: moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ'),
        };
await ipaApiclient.updateVoiceSignature(insuranceApp.externalAppId ?? ', request, corrId, logData);
    }
    return {
        success: true,
        metadata: {
            correlationId: corrId,
              ..voiceMetadata,
        },
    };
};

export const getVoiceSessionData = async (
    corrId: string,
    insuranceAppId: string
o718 ): Promise<GetCurrentVoiceEventstatusReponse> =>
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const logData = {
        correlationId: corrId,
        tenantId,
        schema,
        insuranceAppId,
    };

    logger.info('INFo - Updating Voice SessionData', logData);

const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(corrId, schema,insuranceAppId, tenantId);

    if (undefined === insuranceApp) {
logger.warn('wARN - updateVoiceSessionData: Unable to retrieve insurance app', { insuranceAppId, ...logData });
        return {
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Unable to retrieve the insurance app provided!',
            },
        };
    }

const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
    const id = dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? '';
    const phoneNumber = dataFieldsMap.get(dfi.VoiceSignatureAccessNumber)?.value;
    const accessCode = dataFieldsMap.get(dfi.VoiceSignatureAccessCode)?.value;
    const eventStatus = dataFieldsMap.get(dfi.voicesignatureCallbackstatus)?.value;

if (undefined === id || undefined === phoneNumber || undefined === accessCode || undefined=== eventStatus){
        return {
            success: false,
            errorBody: {
                httpStatusCode: 400,
                error: 'Voice signature status not available.',
            },
        };
    }
    return {
        success: true,
        status: {
            id: Number.parseInt(id, 10),
            phoneNumber,
            accessCode,
            eventStatus: eventStatus as VoiceSessionEventType,
        },
    };
};
