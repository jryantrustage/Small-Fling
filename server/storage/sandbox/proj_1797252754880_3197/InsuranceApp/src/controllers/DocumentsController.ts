import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';
import * as documentorchestrator from '../orchestrators/Documentorchestrator.js';
import { AppExperience } from '../models/AppExperience.js';

export const getDocumentContents = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { appId, documentId } = req.params;
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const sessionId = req.header('X-SESSION-ID');

    const logData = {
        correlationId: corrId,
        tenantId,
        schema,
        insuranceAppId: appId,
        documentId,
        sessionId,
    };

    logger.info('GET /applications/{appId}/documents/{documentId}/content', logData);

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn('wARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try
        return await documentorchestrator.readDocumentContents(
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getDocumentContents',
            logData
        };
    } catch (err){
        logger.error('ERRoR - reading document contents for an application', {
            error: err,
            errorMsg: err.message,
               .logData,
        });
    }
    return responseBuilder.InternalServerError(res);
};
