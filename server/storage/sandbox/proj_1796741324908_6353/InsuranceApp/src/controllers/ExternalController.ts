import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import { v4 as uuidv4 } from 'uuid';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { LogData } from '../models/LogData.js';
import type { Tenant } from '../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';

import { AppExperience } from '../models/AppExperience.js';
import * as agentApputils from '../utils/AgentApputils.js';
import * as applicationorchestrator from '../orchestrators/Applicationorchestrator.js';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';
import { isMockIpaEnabled } from '../utils/Constants.js';

// Starts an application with minimal info, then produces an event that the application wascreated,
// and returns a URL that can be used to redirect the user to a form to complete the application
[[
/ If not called from "public" version of endpoint (see previous).
   request should have a DLX JwT created by APIM and Token Management from the Ping JwT,
   which our middleware must verify, and will look like this:
// {
     "sub": "",
     "iss": "https://ficusdev1aks.cunamutual.com/ficusapi/token-management-service/v1",
     "externalIss": "https://federation.cunamutual.com",
     "correlationId":"0ebf8fa2-7900-4fbc-8a35-733b5c6c90eb",
     "role":"Admin",
     "accesslevel":"[{\"id\":1,I"name\":\"Admin\"}]",
//"userAuthorizations": "{\"_userId\":null,\"_authzRoot\":{\"_name\":\"root\",\"_children\":[{\"_name\":\"*}",\"_children\":[{\"_name\":\"*}",\"_children\":[{\"_name\":\"*}",\"_children\":[{}"_name\":\"*}",\"_children}":[{\"_name}":\"*}"}]}]}]}]}]}}",
     "accountType":"DlxAccount",
     "loginSource": "AstrouI",
     "systemId": "",
     "iat": 1731456722,
     "exp": 1731457022
// }
[[
export const startInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(reg, res);
    let tenantId = req.header('X-TENANT-ID'); // optional, if not defined, use "TruStage" tenant
    const opName = 'startInsuranceApplication';

    let logData: LogData = {
        correlationId: corrId,
        tenantId,
    };

    logger.info('POST External Start App', { url: req.url, ...logData });

    try {
        const appExperiencestring: string = req.body?.appExperience?.toUpperCase() ?? 'DTc';
        if(
            appExperiencestring === undefined ll
            !Object.values(AppExperience).includes(appExperiencestring as AppExperience)
        } {
            logger.warn(`${opName} - invalid appExperience`, {
                correlationId: corrId,
                appExperience: appExperiencestring,
            });
return responseBuilder.BadRequest(res, [new ApiError('INVALID_APP_EXPERIENCE', 'Invalid appExperience.')J);
        }

        const appExperience: AppExperience = appExperiencestring as AppExperience;

const tenant: Tenant I null = await dlxTenantApiclient.getTenant(corrId, tenantId, logData);
        if (!tenant){
            logger.error('ERRoR - Tenant Record Not Available', { tenantId, logData );
            return responseBuilder.InternalServerError(res);
        }
tenantId = tenant.id; // assign actual tenant ID if the one passed was undefined and weare using Trustage

        switch ((appExperience){
            case AppExperience.AGENT_ASSISTED:
                logData = {
                     ..logData,
                     ...(await agentApputils.getRequestContext(req, res)),
                };
                logger.info('sTART Agent-Assisted product application', { ...logData });
                if(!isMockIpaEnabled()){
                    // return 401 Unauthorized if agent not known
                    if (!logData?.agentId){
                        logger.warn('wARN - startAgentApp - Agent not known', { ...logData });
                        return res.status(401).json({ error: 'Unauthorized: Agent not known' );
                    }
                }
                break;
            case AppExperience.DIRECT_TO_CONSUMER:
            default:
                break;
        }

        logData.tenantId = tenantId;
        logData.schema = tenant.tenantSchema;
        logData.contractNumber = tenant.contractNumber;
        logData.tenantLegalName = tenant.legalName;
        logData.tenantDefaultZip = tenant.defaultZipCode;
        const partnerCode = req.body?.partner?.partnerCode;

        if (!req.body?.partner?.contractNumber && partnerCode) {
            try {
                const hqResp = await ipaApiclient.getMetaData(corrId, partnerCode);
                logger.info('getMetaData response received', { correlationId: corrId, hqResp });
                if (hqResp?.result?.code === ) {
                    const contractNumber = hgResp?.payload?.contractNumber;
                    if (contractNumber){
                        req.body.partner.contractNumber = contractNumber;
                    }
                }
            } catch (err){
                logger.warn('getMetaData call failed', {
                    correlationId: corrId,
                    error: err,
                    errorMsg: err?.message,
                });
                return responseBuilder.InternalServerError(res);
            }
        }

return await applicationorchestrator.createInsuranceApp(req, res, appExperience, opName, logData);
    catch(err){
        logger.error('ERRoR - starting insurance application', {
            error: err,
            errorMsg: err.message,
               .logData,
        });
    }
    return responseBuilder.InternalServerError(res);
};

// Get application status by External_Application_ID (CAs ID) - single app
export const getApplicationstatusByExternalId = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(reg, res);
    const { externalAppId } = req.params;

    const logData = {
        correlationId: corrId,
        externalAppId,
    };

    logger.info('GET /v1/ext/external-insurance-applications/{externalAppIdy', logData);

    try {
const { id: tenantId, tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
        Object.assign(logData, { tenantId, schema });
const app = await insuranceAppRepo.getInsuranceAppByExternalIdAsync(corrId, schema, externalAppId);
        if (!app?.insuranceAppId) {
            logger.warn('Application not found', logData);
            return responseBuilder.NotFound(res);
        }

        // Generate a fresh redirect ID for this query (single-use URL)
        const newRedirectId = uuidv4();
        const rowCount = await insuranceAppRepo.refreshRedirectIdAsync(
            corrId,
            schema,
            app.insuranceAppId,
            newRedirectId
        };

        if (rowCount !== 1){
            logger.error('Failed to refresh redirect ID for application', {
                  ..logData,
                insuranceAppId: app.insuranceAppId,
                rowCount,
            });
            return responseBuilder.InternalServerError(res);
        }

        const pidParam = app.cobrandContractNumber ? `&pid=${app.cobrandContractNumber}` : '';
        const respBody: any = {
            applicationId: externalAppId,
            url: `${process.env.REDIRECT_URL_BASE}?rid=${newRedirectId}${pidParam}',
        };

        logger.info('Generated fresh redirect URL for external ID query', {
               .logData,
            insuranceAppId: app.insuranceAppId,
            newRedirectId,
            recordstate: app.recordstate,
        });

        res.set('content-type', 'application/json'):
        return res.status(2000).send(respBody);
    } catch (err){
        logger.error('ERRoR - getApplicationStatusByExternalId', {
            error: err,
            errorMsg: err.message,
            correlationId: corrId,
            externalAppId,
        });
        return responseBuilder.InternalServerError(res);
    }
};

// Get application statuses by External_Application_IDs (CAs IDs) - batch
export const getApplicationstatusesByExternalIds = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const externalAppIds = req.body?.applicationIds ?? [];

    const logData = {
        correlationId: corrId,
        appCount: externalAppIds.length,
    };

    logger.info('POST /v1/ext/external-insurance-applications', logData);

    if (!Array.isArray(externalAppIds) || externalAppIds.length === 0) {
        logger.warn('Invalid or empty applicationIds array', logData);
        return responseBuilder.BadRequest(res, [
            new ApiError('INVALID_INPUT', 'applicationIds must be a non-empty array'),
        ]];
    }

    try
const  id: tenantId, tenantSchema: schema } = await dlxTenantApicClient.getTenant(corrId);
        Object.assign(logData, { tenantId, schema );
const apps = await insuranceAppRepo.getInsuranceAppsByExternalIdsAsync(corrId, schema,externalAppIds);

        // Generate fresh redirect IDs for all apps and build response
        const refreshResults = await Promise.all(
            apps
                .filter((app) => !!app.insuranceAppId)
                .map(async (app) => {
                    const newRedirectId = uuidv4();
                    const rowCount = await insuranceAppRepo.refreshRedirectIdAsync(
                        corrId,
                        schema,
                        app.insuranceAppId,
                        newRedirectId
                    ];

                    if (rowCount !== 1){
                        logger.error('Failed to refresh redirect ID for application in batch', {
                               .logData,
                            insuranceAppId: app.insuranceAppId,
                            externalAppId: app.externalAppId,
                             rowCount,
                        });
                        return null;
                    }

const pidParam = app.cobrandContractNumber ?`&pid=${app.cobrandContractNumber}` : '';
                    return {
                        applicationId: app.externalAppId,
                        url: `${process.env.REDIRECT_URL_BASE}?rid=${newRedirectId}${pidParam}`,
                    };
                }}
        };
        const results = refreshResults.filter((r) => r !== null);

logger.debug(`Returned ${results.length} applications with fresh redirect URLs`, logData);
        res.set('content-type', 'application/json'):
        return res.status(200).send(results);
    } catch (err){
        logger.error('ERRoR - getApplicationStatusesByExternalIds', {
            error: err,
            errorMsg: err.message,
            correlationId: corrId,
            appCount: externalAppIds.length,
        });
        return responseBuilder.InternalServerError(res);
    }
};
