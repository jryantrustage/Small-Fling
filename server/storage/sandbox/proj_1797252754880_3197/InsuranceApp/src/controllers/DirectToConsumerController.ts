import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, getUserFromJwt, logger, responseBuilder } from 'cmfg-dlx-common';
import { getRoleFromJwt } from '../utils/Authorizationutils.js';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';

import { AppExperience } from '../models/AppExperience.js';
import * as applicationorchestrator from '../orchestrators/Applicationorchestrator.js';

// Update a Insurance Application segment data, and return next segment
     - saveMode: default="all", "none" = no save, just echo back, "all" = update all segments
     - section: default=undefined, next section to Progress to
    - segment: default=undefined, next segment to Progress to
export const handleNavigationRequest = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(reg, res);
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

logger.info(`PUT /v1/public/insurance-application-data/${insuranceAppId}`, { ip: req.ip,...logData });

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn('WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationorchestrator.updateInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'handleNavigationRequest',
            logData
        };
    } catch (err){
logger.error('ERRoR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

export const getInsuranceAppCurrentstate = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const { insuranceAppId, redirectId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        tenantId,
        schema,
        insuranceAppId,
        redirectId,
        sessionId,
    };

    if (redirectId){
        logger.info('GET /v1/public/started-insurance-applications/{redirectIdy', logData);
    else{
logger.info('GET /v1/public/insurance-applications/{insuranceAppIdy', { ip: req.ip, ...logData });
        if (undefined === sessionId || sessionId.length < 1) {
            logger.warn('WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }
    }

    try
        return await applicationorchestrator.readInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getInsuranceAppCurrentstate',
            logData
        };
    catch (err) {
logger.error('ERRoR - reading application', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalserverError(res);
};

export const getInsuranceAppQuote = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getuserFromJwt();
    const  id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceAppId,
        sessionId,
    };

    logger.info('GET /v1/public/insurance-application-quote/{insuranceAppId}', logData);

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn('WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationorchestrator.readInsuranceAppQuote(
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'getInsuranceAppQuote',
            logData
        };
    } catch (err){
logger.error('ERRoR - handling navigation request', { error: err, errorMsg: err.message, ...logData }):
    }
    return responseBuilder.InternalServerError(res);
};

export const getInsuranceAppSummary = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(reg, res);
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const sessionId = req.header('X-SESSION-ID');
    const { insuranceAppId } = req.params;

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        tenantId,
        schema,
        insuranceAppId,
        sessionId,
    };

logger.info('GET /v1/public/insurance-application-summaries/{insuranceAppIdy', { ip: req.ip, ...logData });

    // request requires that a session ID be provided, otherwise return 404 Not Found
    if (undefined === sessionId || I sessionId.length < 1) {
        logger.warn('WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try
        return await applicationorchestrator.readInsuranceAppSummary(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getInsuranceAppSummary',
            logData
        };
    } catch (err){
logger.error('ERRoR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

// "Submit" an Insurance Application to Life Systems, for final processing
export const submitInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getuserFromJwt();
    const  id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const { insuranceAppId  = req.params;
    const role = getRoleFromJwt();
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceAppId,
        actorType: role,
        sessionId,
    };

    logger.info('posT /v1/public/insurance-application-submissions/{insuranceAppIdy', { ip:

    // request requires that a session ID be provided, otherwise return 404 Not Found
    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn('wARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationorchestrator.submitInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'submitInsuranceApplication',
            logData
        };
    } catch (err){
logger.error('ERRoR - submitting application to CASv2', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

// Mark an Insurance Application as canceled by the user
export const cancelInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getuserFromJwt();
    const  id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const role = getRoleFromJwt();
    const sessionId = req.header('X-SESSION-ID');
    const reason = req.query.reason as string;

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceAppId,
        reason,
        actorType: role,
        sessionId,
    };

logger.info('POST /v1/public/insurance-application-cancel/{insuranceAppId}', { ip: reg.ip,...logData });

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn('WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try +
        return await applicationorchestrator.cancelInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'cancelInsuranceApplication',
            logData
        };
    } catch (err)
logger.error('ERRoR - canceling application', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};
