import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import type { UpdateVoiceSessionCallbackRequest  from'../models/voice/UpdateVoiceSessionCallbackRequest.js';
import { FailedGetCurrentVoiceEventstatusResponse } from'../models/voice/GetCurrentVoiceEventstatusResponse.js';
import { FailedUpdateVoiceSessionData } from'../models/voice/UpdateVoiceSessionCallbackResponse.js';
import * as voicesignatureService from '../services/VoicesignatureService.js';
import { getRequestContext } from '../utils/AgentApputils.js';

const handlesignatureApiError = (
    errorResponse: { httpstatusCode: number; error: string },
    res: MicroserviceResponse
): MicroserviceResponse => {
    switch (errorResponse.httpstatusCode) +
        case 400:
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'VOICE_SIGNATURE_REPORTS_BAD_REQUEST',
                     'The Insurance Provider Adapter reported a 400! ${errorResponse.error'
                },
            ]);
        case 401:
            return responseBuilder.Unauthorized(res, [
new ApiError('VOICE_SIGNATURE_UNAUTHORIZED', 'Insurance App cannot call Insurance Provider Adapter!'),
            ]);
        case 500:
            return responseBuilder.InternalServerError(res);
        default:
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'UNKNOWN_IPA_ERROR',
`IPA returned a status of ${errorResponse.httpstatusCode} and the error text we have is $lerrorResponse.error}`
                },
            ]];
    }
};

export const updateVoiceCallback = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(reg, res);
    const opName = 'Receive Signature API Callback';
    const request = req.body as UpdateVoiceSessionCallbackRequest;

    if (undefined === request) {
        logger.warn(`${opName} - request body required and needs to follow request format!`, {
            correlationId: corrId,
            request: req.body.
        });
return responseBuilder.BadRequest(res, [new ApiError('INVALID_REQUEsT_BODY', 'Invalid callback body.')J);
    }

    const response = await voiceSignatureService.updateVoiceSessionData(
        corrId,
        request.type,
        request.data.signatureSessionId,
        request.data.metadata
    ];

    if (response.success) {
        return responseBuilder.Ok(res, response.metadata);
    }

    const errorResponse = response as FailedUpdateVoiceSessionData;

    return handlesignatureApiError(errorResponse.errorBody, res);
};

export const getCurrentVoiceEvent = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const logData: LogData = await getRequestContext(req, res);
    const corrId = logData.correlationId as string;
    const opName = 'Receive Current Voice Event Status';
    const { insuranceAppId } = req.params;

    logger.info(opName, { ...logData, insuranceAppId );

    // return 400 if tenant was specified and not found
    if (!logData.tenantId) {
logger.warn(`WARN - ${opName} - Tenant not found for specified X-TENANT-ID`, {...logData });
        return res.status(400).json({ error: 'Bad Request: Tenant not found' });
    }
    // return 401 Unauthorized if agent not known
    if (!logData?.agentId){
        logger.warn(`wARN - ${opName} - Agent not known`, { ...logData });
        return res.status(401).json({ error: 'Unauthorized: Agent not known' });
    }

    if (undefined === insuranceAppId | insuranceAppId === ') {
        logger.warn(`${opName} - Insurance App ID required to complete request!`, {
            correlationId: corrId,
            insuranceAppId,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('MISSING_INSURANCE_APP_ID', 'Missing Insurance Application ID'),
        ]];
    }

    const response = await voiceSignatureService.getVoiceSessionData(corrId, insuranceAppId);

    if (response.success) {
        return responseBuilder.Ok(res, response.status);
    }

    const errorResponse = response as FailedGetCurrentVoiceEventStatusResponse;

    return handlesignatureApiError(errorResponse.errorBody, res);
};
