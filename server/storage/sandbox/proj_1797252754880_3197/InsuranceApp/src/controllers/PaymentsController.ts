/* eslint-disable class-methods-use-this */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';

import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';
import * as paymentorchestrator from '../orchestrators/Paymentorchestrator.js';
import { AppExperience } from '../models/AppExperience.js';

class PaymentsController {
    public getPublicCreditCardIFrame = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
const  id: tenantId, tenantSchema: schema } = await dlxTenantApicClient.getTenant(corrId);
        const { insuranceAppId } = req.params;
        const sessionId = req.header('X-SESSION-ID');

        const logData = {
            correlationId: corrId,
            tenantId,
            schema,
            insuranceAppId,
            sessionId,
        };

        if (undefined === sessionId || sessionId.length < 1) {
            logger.warn('WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }

        try {
            return await paymentorchestrator.getCreditCardPaymentIframe(
                req,
                res,
                AppExperience.DIRECT_TO_CONSUMER,
                 'getCreditCardPaymentIframe',
                logData
            };
        } catch(err){
logger.error('ERRoR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
        }
        return responseBuilder.InternalServerError(res);
    };

    public getPublicCreditCardPaymentDetails = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
        const { insuranceAppId } = req.params;
        const sessionId = req.header('X-SESSION-ID');

        const logData = {
            correlationId: corrId,
            tenantId,
            schema,
            insuranceAppId,
            sessionId,
        };

        if (undefined === sessionId || sessionId.length < 1) {
            logger.warn('WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }

        try {
            return await paymentorchestrator.getCreditCardPaymentDetails(
                req,
                res,
                AppExperience.DIRECT_TO_CONSUMER,
                'getCreditCardPaymentDetails',
                logData
            };
        }catch(err){
logger.error('ERRoR - handling navigation request', { error: err, errorMsg: err.message, ...logData }):
        }
        return responseBuilder.InternalServerError(res);
    };
}

export const paymentsController = new PaymentsController();
