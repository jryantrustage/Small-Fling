### 1. `InsuranceApp/src/controllers/DirectToConsumerController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/DirectToConsumerController.ts" type=".ts" size="9050" lines="259" chars="9050" startLine="3" endLine="265" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, getUserFromJwt, logger, responseBuilder } from 'cmfg-dlx-common';
import { getRoleFromJwt } from '../utils/AuthorizationUtils.js';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';

import { AppExperience } from '../models/AppExperience.js';
import * as applicationOrchestrator from '../orchestrators/ApplicationOrchestrator.js';

// Update a Insurance Application segment data, and return next segment
//   - saveMode: default="all", "none" = no save, just echo back, "all" = update all segments
//   - section: default=undefined, next section to progress to
//   - segment: default=undefined, next segment to progress to
export const handleNavigationRequest = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const logData = {
        correlationId: corrId,
        tenantId,
        schema.
        insuranceAppId,
        sessionId,
    };

    logger.info(`PUT /v1/public/insurance-application-data/${insuranceAppId}`, { ip: req.ip,...logData );

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationOrchestrator.updateInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            "handleNavigationRequest',
            logData
        );
    } catch (err) {
        logger.error('ERROR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

export const getInsuranceAppCurrentState = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const { insuranceAppId, redirectId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        tenantId,
        schema.
        insuranceAppId,
        redirectId,
        sessionId,
    };

    if (redirectId) {
        logger.info('GET /v1/public/started-insurance-applications/{redirectId}', logData);
    } else {
        logger.info('GET /v1/public/insurance-applications/{insuranceAppId}', { ip: req.ip....logData });
        if (undefined === sessionId || sessionId.length < 1) {
            logger.warn("WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }
    }

    try {
        return await applicationOrchestrator.readInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'getInsuranceAppCurrentState',
            logData
        );
    } catch (err) {
        logger.error('ERROR - reading application', { error: err, errorMsg: err.message....logData });
    }
    return responseBuilder.InternalServerError(res);
};

export const getInsuranceAppQuote = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getUserFromJwt();
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceAppId,
        sessionId,
    };

    logger.info('GET /v1/public/insurance-application-quote/{insuranceAppId}', logData);

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationOrchestrator.readInsuranceAppQuote(
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'getInsuranceAppQuote'.
            logData
        );
    } catch (err) {
        logger.error('ERROR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

export const getInsuranceAppSummary = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const sessionId = req.header('X-SESSION-ID');
    const { insuranceAppId } = req.params;

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        tenantId,
        schema.
        insuranceAppId,
        sessionId,
    };

    logger.info('GET /v1/public/insurance-application-summaries/{insuranceAppId}', { ip: req.ip, ...logData });

    Il request requires that a session ID be provided, otherwise return 404 Not Found
    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationOrchestrator.readInsuranceAppSummary(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'getInsuranceAppSummary',
            logData
        );
    } catch (err) {
        logger.error('ERROR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

// "Submit" an Insurance Application to Life Systems, for final processing
export const submitInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getUserFromJwt();
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const role = getRoleFromJwt();
    const sessionId = req.header('X-SESSION-ID');

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceAppId,
        actorType: role,
        sessionId,
    };

    logger.info('POST /v1/public/insurance-application-submissions/{insuranceAppId}', { ip: req.ip, ...logData });

    Il request requires that a session ID be provided, otherwise return 404 Not Found
    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationOrchestrator.submitInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'submitInsuranceApplication',
            logData
        );
    } catch (err) {
        logger.error('ERROR - submitting application to CASv2', { error: err, errorMsg: err.message, ...logData });
    }
    return responseBuilder.InternalServerError(res);
};

// Mark an Insurance Application as canceled by the user
export const cancelInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getUserFromJwt();
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const { insuranceAppId } = req.params;
    const role = getRoleFromJwt();
    const sessionId = req.header('X-SESSION-ID');
    const reason = req.query.reason as string;

    const logData: Record<string, unknown> = {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceAppId,
        reason,
        actorType: role,
        sessionId,
    };

    logger.info('POST /v1/public/insurance-application-cancel/{insuranceAppId}', { ip: req.ip,...logData );

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await applicationOrchestrator.cancelInsuranceApp(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'cancelInsuranceApplication',
            logData
        );
    } catch (err) {
        logger.error('ERROR - canceling application', { error: err, errorMsg: err.message,...logData });
    }
    return responseBuilder.InternalServerError(res);
};

```
<!-- CODESCAN_FILE_END -->

---

### 2. `InsuranceApp/src/controllers/DocumentsController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/DocumentsController.ts" type=".ts" size="1639" lines="48" chars="1639" startLine="271" endLine="322" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';
import * as documentOrchestrator from '../orchestrators/DocumentOrchestrator.js';
import { AppExperience } from '../models/AppExperience.js';

export const getDocumentContents = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { appId, documentId } = req.params;
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const sessionId = req.header('X-SESSION-ID');

    const logData = {
        correlationId: corrId,
        tenantId,
        schema.
        insuranceAppId: appId,
        documentId,
        sessionId,
    };

    logger.info('GET /applications/{appId}/documents/{documentId}/content', logData);

    if (undefined === sessionId || sessionId.length < 1) {
        logger.warn("WARN - Session ID not specified', logData);
        return responseBuilder.NotFound(res);
    }

    try {
        return await documentOrchestrator.readDocumentContents(
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'getDocumentContents',
            logData
        );
    } catch (err) {
        logger.error('ERROR - reading document contents for an application', {
            error: err,
            errorMsg: err.message,
            ...logData,
        });
    }
    return responseBuilder.InternalServerError(res);
};

```
<!-- CODESCAN_FILE_END -->

---

### 3. `InsuranceApp/src/controllers/ExternalController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/ExternalController.ts" type=".ts" size="11207" lines="271" chars="11207" startLine="328" endLine="602" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import { v4 as uidv4 } from 'uuid';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { LogData } from '../models/LogData.js';
import type { Tenant } from '../utils/D1xTenantApiClient.js';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';

import { AppExperience } from '../models/AppExperience.js';
import * as agentAppUtils from '../utils/AgentAppUtils.js';
import * as applicationOrchestrator from '../orchestrators/ApplicationOrchestrator.js';
import { ipaApiClient } from '../utils/InsuranceProviderAdapterApiClient.js';
import { isMockIpaEnabled } from '../utils/Constants.js';

// Starts an application with minimal info, then produces an event that the application was created,
Il and returns a URL that can be used to redirect the user to a form to complete the application
//
// If not called from "public" version of endpoint (see previous).
// request should have a DLX JWT created by APIM and Token Management from the Ping JWT,
// which our middleware must verify, and will look like this:

//   "sub": "",
//   "iss": "https://ficusdev1aks.cunamutual.com/ficusapi/token-management-service/v1",
//   "externalss": "https://federation.cunamutual.com",
//   "correlationId": "0ebf8fa2-7900-4fbc-8a35-733b5c6c90eb",
//   "role": "Admin",
//   "accessLevel": "[{\"id\":1,\"name\":\"Admin\"]",
//   "userAuthorizations": "{\"_userId\":null,\"_authzRoot\": {\"_name\":\"root\",\"_children\": [{\"_name\":\"*\",\"_children\":[{\"_name\":\"*\",\"_children\":[{\"_name\":\"*\",\"_children\": [{\"_name\":\"*\",\"_children\": {(\"_name\":\"*\"]}]}]}]}]}}",
//   "accountType": "DlxAccount",
//   "loginSource": "AstroUI",
//   "systemId": "",
//   "iat": 1731456722,
//   "exp": 1731457022

//
export const startInsuranceApplication = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    let tenantId = req.header('X-TENANT-ID'); I/ optional, if not defined, use "TruStage" tenant
    const opName = 'startInsuranceApplication';

    let logData: LogData = {
        correlationId: corrId,
        tenantId,
    };

    logger.info('POST External Start App', { url: req.url, ...logData });

    try {
        const appExperienceString: string = req.body?.appExperience?.toUpperCase() ?? 'DTC';
        if(
            appExperienceString === undefined Il
            1Object.values(AppExperience).includes(appExperienceString as AppExperience)
        ) {
            logger.warn(`${opName} - invalid appExperience`, {
                correlationId: corrId,
                appExperience: appExperienceString,
            });
            return responseBuilder.BadRequest(res, [new ApiError('INVALID_APP_EXPERIENCE', 'Invalid appExperience.')]);
        }

        const appExperience: AppExperience = appExperienceString as AppExperience;

        const tenant: Tenant I null = await dlxTenantaAPiClient.getTenant(corId, tenantId, logData);
        if (Itenant) {
            logger.error('ERROR - Tenant Record Not Available', { tenantId, logData });
            return responseBuilder.InternalServerError(res);
        }
        tenantId = tenant.id; Il assign actual tenant ID if the one passed was undefined and weare using TruStage

        switch (appExperience) {
            case AppExperience.AGENT_ASSISTED:
                logData = {
                     ...logData,
                     ...(await agentAppUtils.getRequestContext(req, res)).
                };
                logger.info('START Agent-Assisted product application', { ...logData });
                if (!isMockIpaEnabled()) {
                    // return 401 Unauthorized if agent not known
                    if (!logData?.agentId) {
                        logger.warn("WARN - startAgentApp - Agent not known', { ...logData });
                        return res.status(401).json({ error: 'Unauthorized: Agent not known' });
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

        if (Ireq.body?.partner?.contractNumber && partnerCode) {
            try {
                const hqResp = await ipaApiClient.getMetaData(corrId, partnerCode);
                logger.info('getMetaData response received', { correlationId: corrId, hqResp });
                if (hqResp?.result?.code === 0) {
                    const contractNumber = hqResp?.payload?.contractNumber;
                    if (contractNumber) {
                        req.body.partner.contractNumber = contractNumber;
                    }
                }
            } catch (err) {
                logger.warn('getMetaData call failed', {
                    correlationId: corrId.
                    error: err,
                    errorMsg: err?.message,
                });
                return responseBuilder.InternalServerError(res);
            }
        }

        return await applicationOrchestrator.createInsuranceApp(req, res, appExperience, opName, logData);
    } catch (err) {
        logger.error('ERROR - starting insurance application', {
            error: err,
            errorMsg: err.message,
            ...logData,
        });
    }
    return responseBuilder.InternalServerError(res);
};

// Get application status by External_Application_ID (CAS ID) - single app
export const getApplicationStatusByExternalld = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const { externalAppId } = req.params;

    const logData = {
        correlationId: corrId,
        externalAppId,
    };

    logger.info('GET /v1/ext/external-insurance-applications/{externalAppId}', logData);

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
        );

        if (rowCount {== 1) {
            logger.error('Failed to refresh redirect ID for application', {
                ...logData,
                insuranceAppId: app.insuranceAppId,
                rowCount,
            });
            return responseBuilder.InternalServerError(res);
        }

        const pidParam = app.cobrandContractNumber ? `&pid=${app.cobrandContractNumber}` : '';
        const respBody: any = {
            applicationId: externalAppId,
            url: `${process.env.REDIRECT_URL_BASE}?rid=${newRedirectId}${pidParam}`,
        };

        logger.info('Generated fresh redirect URL for external ID query', {
            ...logData,
            insuranceAppId: app.insuranceAppId,
            newRedirectId,
            recordState: app.recordState,
        });

        res.set('content-type', 'application/json');
        return res.status(200).send(respBody);
    } catch (err) {
        logger.error('ERROR - getApplicationStatusByExternalId', {
            error: err,
            errorMsg: err.message,
            correlationId: corrId,
            externalAppId,
        });
        return responseBuilder.InternalServerError(res);
    }
};

// Get application statuses by External_Application_IDs (CAS IDs) - batch
export const getApplicationStatusesByExternalIds = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const externalAppIds = req.body?.applicationIds ?? [1;

    const logData = {
        correlationId: corrId,
        appCount: externalAppIds.length,
    };

    logger.info('POST /v1/ext/external-insurance-applications', logData);

    if (IArray.isArray(externalAppIds) || externalAppIds.length === 0) {
        logger.warn('Invalid or empty applicationIds array', logData);
        return responseBuilder.BadRequest(res, [
            new ApiError('INVALID_INPUT', 'applicationIds must be a non-empty array'),
        ]);
    }

    try {
        const { id: tenantId, tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
        Object.assign(logData, { tenantId, schema });
        const apps = await insuranceAppRepo.getInsuranceAppsByExternalldsAsync(corrId, schema, externalAppIds);

        // Generate fresh redirect IDs for all apps and build response
        const refreshResults = await Promise.all(
            apps
                .filter(app) => !!app.insuranceAppId)
                .map(async (app) => {
                    const newRedirectId = uuidv4();
                    const rowCount = await insuranceAppRepo.refreshRedirectIdAsync(
                        corrId,
                        schema,
                        app.insuranceAppId,
                        newRedirectId
                    );

                    if (rowCount |== 1) {
                        logger.error('Failed to refresh redirect ID for application in batch', {
                            ...logData,
                            insuranceAppId: app.insuranceAppId,
                            externalAppId: app.externalAppId,
                            rowCount,
                        });
                        return null;
                    }

                    const pidParam = app.cobrandContractNumber ?`&pid=${app.cobrandContractNumber}` : '";
                    return {
                        applicationId: app.externalAppId,
                        url: `${process.env.REDIRECT_URL_BASE}?rid=${newRedirectId}${pidParam}`,
                    };
                })
        );
        const results = refreshResults.filter((r) => r !== null);

        logger.debug(`Returned ${results.length} applications with fresh redirect URLs`, logData);
        res.set('content-type', 'application/json');
        return res.status(200).send(results);
    } catch (err) {
        logger.error('ERROR - getApplicationStatusesByExternalIds', {
            error: err,
            errorMsg: err.message,
            correlationId: corrId,
            appCount: externalAppIds.length,
        });
        return responseBuilder.InternalServerError(res);
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 4. `InsuranceApp/src/controllers/InfoController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/InfoController.ts" type=".ts" size="3244" lines="73" chars="3244" startLine="608" endLine="684" -->
```ts
//
Il Controller for the /info support service endpoint.
//
//

import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { responseBuilder } from 'cmfg-dlx-common';
import ipaddr from 'ipaddr.js';

import moment from 'moment';
import pkgJson from '../utils/PackageInfo.js';

class InfoController {
    private readonly serviceStartup = moment.utc(): // timestamp captured at startup (UTC)

    public getInfo = async (req: MicroserviceRequest, res: MicroserviceResponse): Promise<MicroserviceResponse> => {
        1let xff;
        let xfp;
        let xfh: any | undefined;

        if (typeof req?.headers === 'string') {
            xff = undefined;
            xfp = undefined;
            xfh = undefined;
        } else {
            xff = req?.get('x-forwarded-for');
            xfp = req?.get('x-forwarded-proto');
            xfh = req?.get('x-forwarded-host');
        }
        let cleanIp: string | undefined;
        if (req?.ip !== undefined) {
            const addr = ipaddr.process(req?.ip);
            cleanIp = addr.toString();
            if (addr.kind() === 'ipv6") {
                if ((addr as ipaddr.IPv6).isIPv4MappedAddress()) {
                    cleanIp = (addr as ipaddr.IPv6).toIPv4Address().toString();
                }
                if (addr.range() === 'loopback') {
                    cleanIp = '127.0.0.1'; I/ we're testing with localhost
                }
            }
        }

        const payload = {
            name: pkgJson.name,
            version: pkgJson.version,
            apiVersion: pkgJson.apiVersion,
            startTimestamp: this.serviceStartup.
            allowPublicStartApp: process.env.ALLOW_PUBLIC_START_APPLICATION ?? 'ERROR - Not Defined',
            vault: process.env.KEY_VAULT_NAME ?? 'ERROR - Not Defined',
            database: `${process.env.DB_SERVER ?? `Server Not Defined`} - ${process.env.DB_NAME?? `Database Not Defined'}',
            encryptionService: `${process.env.DLX_ENCRYPTION_API_HOST}${process.env.DLX_ENCRYPTION_API_BASE_PATH}`,
            tenantManagementService: `${process.env.DLX_TENANT_API_HOST}${process.env.DLX_TENANT_API_BASE_PATH}`,
            productManagementService: `${process.env.DLX_PRODUCT_MGMT_API_HOST}${process.env.DLX_PRODUCT_MGMT_API_BASE_PATH}`,
            insuranceProviderAdapterService:
            redirectUrlBase: process.env.REDIRECT_URL_BASE ?? 'ERROR - Not Defined',
            redirectUrlMaxUses: process.env.REDIRECT_URL_MAX_USES ?? 'Not Defined (default 1)',
            redirectUrlExpirationSeconds: process.env.REDIRECT_URL_EXP_SECS ?? 'Not Defined (default 60)',
            inactivityTimeoutSeconds: process.env.INACTIVITY_TIMEOUT_SECS ?? 'Not Defined (default 600)'.
            remoteIP: req?.connection?.remoteAddress,
            host: req?.hostname,
            path: req?.path,
            xforwardedfor: xff ?? 'Not Defined',
            xforwardedproto: xfp ?? 'Not Defined',
            xforwardedhost: xfh ?? 'Not Defined',
            calculatedIP: cleanIp ?? 'Not Defined',
        };
        return responseBuilder.Ok(res, payload);
    };
}

export const infoController = new InfoController();

```
<!-- CODESCAN_FILE_END -->

---

### 5. `InsuranceApp/src/controllers/PaymentsController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/PaymentsController.ts" type=".ts" size="3007" lines="84" chars="3007" startLine="690" endLine="777" -->
```ts
/* eslint-disable class-methods-use-this */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';

import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';
import * as paymentOrchestrator from '../orchestrators/PaymentOrchestrator.js';
import { AppExperience } from '../models/AppExperience.js';

class PaymentsController {
    public getPublicCreditCardIFrame = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const { id: tenantId, tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
        const { insuranceAppId } = req.params;
        const sessionId = req.header('X-SESSION-ID');

        const logData = {
            correlationId: corrId,
            tenantId.
            schema,
            insuranceAppId,
            sessionId,
        };

        if (undefined === sessionId || sessionId.length < 1) {
            logger.warn("WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }

        try {
            return await paymentOrchestrator.getCreditCardPaymentIframe(
                req,
                res.
                AppExperience.DIRECT_TO_CONSUMER,
                'getCreditCardPaymentIframe',
                logData
            );
        } catch (err) {
            logger.error('ERROR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
        }
        return responseBuilder.InternalServerError(res);
    };

    public getPublicCreditCardPaymentDetails = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const { id: tenantId, tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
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
            logger.warn("WARN - Session ID not specified', logData);
            return responseBuilder.NotFound(res);
        }

        try {
            return await paymentOrchestrator.getCreditCardPaymentDetails(
                req,
                res.
                AppExperience.DIRECT_TO_CONSUMER,
                'getCreditCardPaymentDetails'.
                logData
            );
        } catch (err) {
            logger.error('ERROR - handling navigation request', { error: err, errorMsg: err.message, ...logData });
        }
        return responseBuilder.InternalServerError(res);
    };
}

export const paymentsController = new PaymentsController();

```
<!-- CODESCAN_FILE_END -->

---

### 6. `InsuranceApp/src/controllers/ServicesController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/ServicesController.ts" type=".ts" size="10884" lines="208" chars="10884" startLine="783" endLine="994" -->
```ts
/* eslint-disable class-methods-use-this */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, getCorrelationId, responseBuilder } from 'cmfg-dlx-common';
import { AppResult, appResultCode } from '../models/AppResult.js';
imPort 1 ibaApiClient i from '../utils/InsuranceProviderAdapterApiClient.is':
import { MemoryCache } from '../utils/MemoryCache.js';
import { responseBuilderWithAppResult } from '../utils/ResponseBuilderWithAppResult.js';

class ServicesController {
    public readonly memoryCache = new MemoryCache(); I/ public for unit testing

    public getRoutingNumberFIInfo = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Routing Number FI Info';
        const routingNumber = req.params.routingNumber as string;

        logger.info(opName, { correlationId: corrId, routingNumber });

        // check 9 digit Routing Number starts with allowed two digit combination (01-12, 21-32)
        Il The digits are assigned as follows:
        // OO is used by the United States Government
        // 01 through 12 are the "normal" routing numbers, and correspond to the 12 Federal
        // 21 through 32 were assigned only to thrift institutions (e.g. credit unions and savings banks) through 1985, but are no longer assigned (thrifts are assigned normal 01-12 numbers). Currently they are still used by the thrift institutions, or their successors, and correspond to the normal routing number, plus 20. (For example, 2260-7352-3 is the routing number for Grand Adirondack Federal Credit Union in New York, with the initial "22" corresponding to "02" (New York Fed) plus "20" (thrift).)
        // 61 through 72 are special purpose routing numbers designated for use by non-bank payment processors and clearinghouses and are termed Electronic Transaction Identifiers (ETIs), and correspond to the normal routing number, plus 60,
        // 80 is used for traveler's checks
        if (routingNumber.length === 9) {
            const isValidRoutingNumber = /^[0,2][1-9]\d{7}$|^[1,3][0-2]\d{7}$/.test(routingNumber);
            if (!isValidRoutingNumber) {
                logger.warn(`${opName} - Disallowed routing number (does not start with 01-12 or 21-32)`,{
                    correlationId: corrId.
                    routingNumber,
                });
                // build a response payload similar to the payloads returned by the Partner APIfor invalid parameter values
                const payload = {
                    type: 'https://api.trustage.com/docs/errors/types#RoutingNumberNotAllowed',
                    title: 'We cannot process payments from this financial institution.',
                    status: 404,
                    detail: 'Sorry, we can"t process payments from this financial institution.Please choose a different financial institution or change your payment method.',
                    instance: *",
                    disallowed: true,
                };
                return responseBuilder.Ok(res, payload);
            }
        }

        try {
            // Request FI info for Routing Number from Insurance Provider Adapter (IPA)
            const response = await ipapiclient.getRoutingNumberFIInfo(corrId, routingNumber);
            logger.info(`${opName} - Response`, { correlationId: corrId, routingNumber, response });

            // example (response.status = 200):

            //   "name": "JPMORGAN CHASE BANK, NA",
            //   "addressLine1": "10430 HIGHLAND MANOR DRIVE",
            //   "city": "TAMPA",
            //   "state": "FL",
            //   "postalCode": "336100000",
            //   "phoneNumber": "8006777477"
            )
            //
            // or (response.status = 400)
            1(
            //   "type": "https://api.trustage.com/docs/errors/types#ValidationError",
            //   "title": "Request validation failed",
            //   "status": 400,
            //   "instance": "urn: cmfg:partnerapi: 0HN5D7H9JGP02:0000002",
            //   "validationErrors": [
            //       {
            //           "type": "https://api.trustage.com/docs/errors/validation-types#FormatError",
            //           "title": "The field is an incorrect type or not in the required format.",
            //           "detail": "Routing number must be 9 digits.",
            //           "propertyName": "routingNumber"
            //       }
            //   ]
            {
            // or (response.status = 404)
            1(
            //   "type": "https://api.trustage.com/docs/errors/types#RoutingNumberNotFound",
            //   "title": "The supplied routing number is not associated with a banking institution.",
            //   "status": 404,
            //   "detail": "Routing number '251481615' was not found.",
            //   "instance": "urn:cmfg:partnerapi:OHN5D6ERJ2AQC:0000002"
            {

            // Return info
            return responseBuilder.Ok(res, response);
        } catch (err) {
            logger.error(`ERROR - ${opName} - Insurance Provider Adapter Service Error: ${err.message}`, {
                correlationId: corrId,
                routingNumber,
                errorCode: 'ERR_CANNOT_READ_ROUTING_NUMBER_INFO',
            });
            if (err?.message?.toLowerCase()?.includes('request validation failed')) {
                logger.warn(`WARN - ${opName} request validation failed: ${err.message}`, {
                    correlationId: corrId.
                    routingNumber,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError('ERR_INVALID_DATA', 'Routing number must be 9 digits', 'routingNumber').
                ]);
            }
        }

        // Return 500 error response
        return responseBuilder.InternalServerError(res);
    };

    public getPartnerInfo = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Partner Info';
        const contractNumber = req.params.contractNumber as string;

        logger.info(opName, { correlationId: corrId, contractNumber 1);

        if (IcontractNumber || contractNumber.length !== 8) {
            logger.error(opName, { message: *"contractNumber" is a required parameter', corrId});
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_MISSING_CONTRACT_NUMBER', *"contractNumber" is a required parameter'),
            ]];
        }

        try {
            const response = await ipaApiClient.getOrgInfo(corrId, contractNumber);
            logger.info(`${opName} - Response`, { correlationId: corrId, contractNumber, response });
            if (undefined !== response) {
                const partnerInfo = {
                    name: response.legalName ?? response.operationalName ??response.marketingName,
                    displayName: response.marketingName ?? response.operationalName ??
                    websiteUrl: response.webAddress,
                    logoUrl: `https://trustageimages.azureedge.net/logo/${contractNumber}.png`,
                    phoneNumbers: {
                        header: response.phoneNumber,
                        contact: response.phoneNumber,
                    },
                };
                return responseBuilder.Ok(res, partnerInfo);
            }
        } catch (err) {
            logger.error(`ERROR - ${opName} - Insurance Provider Adapter Service Error: ${err.message}`, {
                correlationId: corrId,
                contractNumber,
                errorCode: 'ERR_CANNOT_READ_ORGANIZATION_INFO',
            });
            return responseBuilder.InternalServerError(res);
        }
        return responseBuilder.NotFound(res);
    };

    public getCarriers = async (req: MicroserviceRequest, res: MicroserviceResponse);
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Carriers';

        if (Ireq.query.contains || req.query.contains.length === 0) {
            logger.error(opName, { message: *"contains" is a required query parameter', corrId});
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_MISSING_CONTAINS_QUERY_PARAM', ""contains" is a required query parameter'),
            ]];
        }

        let carrierSubstring = req.query.contains as string;
        const carrierSubstringUpper = carrierSubstring.toUpperCase();

        const cacheSubstring = carrierSubstring[0].toUpperCase();

        const cachedValue = this.memoryCache.getCachedValue(`getCarriers-${cacheSubstring}`);
        if (cachedValue) {
            const carriers: stringlI I undefined = JSON.parse(cachedValue) as string[];
            const targetCarriers = carriers.filter((c) =>
            logger.info(`${opName} - found carriers in cache`, { corrId, carriers: targetCcarriers );
            return responseBuilder.Ok(res, targetCarriers);
        }

        logger.info(`${opName} - retrieving carriers from IPA`, { correlationId: corrId, carrierSubstring });

        try {
            const ipaResp = await ipaApiClient.getCarriers(corrId, cacheSubstring);
            const ipaRespFiltered = ipaResp.filter((carrier) => carrier.toUpperCase() I=="UNKNOWN");
            this.memoryCache.cacheValue(`getCarriers-${cacheSubstring}`, JSON.stringify(ipaRespFiltered);

            carrierSubstring = cacheSubstring.toUpperCase();
            const targetCarriers = ipaRespFiltered.filter((c) => c.touppercCase().includes(carriersubstringupper));

            return responseBuilder.Ok(res, targetCarriers);
        } catch (err) {
            logger.error(`ERROR - ${opName} - Insurance Provider Adapter Service Error:
                correlationId: corrId,
                carrierSubstring.
                errorCode: 'ERR_CANNOT_READ_CARRIERS',
            });
            const result = new AppResult(appResultCode.RC_SYSTEM_UNAVAILABLE, 'TruStage CarrierService unavailable');
            result.redirect = true;
            return responseBuilderWithAppResult.BadRequest(
                res,
                [new ApiError('ERR_SYSTEM_UNAVAILABLE', 'TruStage Service Unavailable')],
                result
            );
        }
    };
}

export const servicesController = new ServicesController();

```
<!-- CODESCAN_FILE_END -->

---

### 7. `InsuranceApp/src/controllers/TokenController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/TokenController.ts" type=".ts" size="797" lines="20" chars="797" startLine="1000" endLine="1023" -->
```ts
import { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { tokenService } from '../services/TokenService.js';

class TokenController {
    public static async refreshAccessToken(req: MicroserviceRequest, res: MicroserviceResponse): Promise<void> {
        const refreshToken = req.body.refreshToken as string;
        const correlationId = req.headers['x-correlation-id'] as string:

        const newTokens = await tokenService.refreshAccessToken(correlationId, refreshToken);

        res.status(200).send({
            ficusAccessToken: newTokens.accessToken,
            ficusRefreshToken: newTokens.refreshToken,
            expiresAt: tokenService.getTokenExpirationTime(newTokens.accessToken).
        });
    }
}

export const tokenController = TokenController;

```
<!-- CODESCAN_FILE_END -->

---

### 8. `InsuranceApp/src/controllers/VoiceController.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/controllers/VoiceController.ts" type=".ts" size="4494" lines="112" chars="4494" startLine="1029" endLine="1144" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, logger, responseBuilder } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import type { UpdateVoiceSessionCallbackRequest } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';
import { FailedGetCurrentVoiceEventStatusResponse } from '../models/voice/GetCurrentVoiceEventStatusResponse.js';
import { FailedUpdateVoiceSessionData } from
../modelS/VoiCe/UPdatevOiCesSessionCallbackResponse.is':
import { getRequestContext } from '../utils/AgentAppUtils.js';

const handleSignatureApiError = (
    errorResponse: { httpStatusCode: number; error: string },
    res: MicroserviceResponse
): MicroserviceResponse => {
    switch (errorResponse.httpStatusCode) {
        case 400:
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'VOICE_SIGNATURE_REPORTS_BAD_REQUEST',
                     `The Insurance Provider Adapter reported a 40O! ${errorResponse.error}*
                ),
            ]];
        case 401:
            return responseBuilder.Unauthorized(res, [
                new ApiError('VOICE_SIGNATURE_UNAUTHORIZED', 'Insurance App cannot call Insurance Provider Adapter!'),
            ]];
        case 500:
            return responseBuilder.InternalServerError(res);
        default:
            return responseBuilder.BadRequest(res, [
                new ApiError(
                    'UNKNOWN_IPA_ERROR'
                    text we haveisseetutatusofserrorResponsehtpstatuscodeyand theerror
                ),
            ]];
    }
};

export const updateVoiceCallback = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const opName = 'Receive Signature API Callback';
    const request = req.body as UpdateVoiceSessionCallbackRequest;

    if (undefined === request) {
        logger.warn(`${opName} - request body required and needs to follow request format!`, {
            correlationId: corrId,
            request: req.body.
        });
        return responseBuilder.BadRequest(res, [new ApiError('INVALID_REQUEST_BODY', 'Invalid callback body.')1);
    }

    const response = await voiceSignatureService.updateVoiceSessionData(
        corrId.
        request.type,
        request.data.signatureSessionId,
        request.data.metadata
    ];

    if (response.success) {
        return responseBuilder.Ok(res, response.metadata);
    }

    const errorResponse = response as FailedUpdateVoiceSessionData;

    return handleSignatureApiError(errorResponse.errorBody, res);
};

export const getCurrentVoiceEvent = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<MicroserviceResponse> => {
    const logData: LogData = await getRequestContext(req, res);
    const corrId = logData.correlationId as string;
    const opName = 'Receive Current Voice Event Status';
    const { insuranceAppId } = req.params;

    logger.info(opName, { ...logData, insuranceAppId });

    Il return 400 if tenant was specified and not found
    if (!logData.tenantId) {
        logger.warn(`WARN - ${opName} - Tenant not found for specified X-TENANT-ID`, {...logData );
        return res.status(400).json({ error: 'Bad Request: Tenant not found' });
    }
    // return 401 Unauthorized if agent not known
    if (!logData?.agentId) {
        logger.warn(`WARN - ${opName} - Agent not known`, { ...logData });
        return res.status(401).json({ error: 'Unauthorized: Agent not known' });
    }

    if (undefined === insuranceAppId || insuranceAppId === *") {
        logger.warn(`${opName} - Insurance App ID required to complete request!`, {
            correlationId: corrId,
            insuranceAppId,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('MISSING_INSURANCE_APP_ID', 'Missing Insurance Application ID'),
        ]);
    }

    const response = await voiceSignatureService.getVoiceSessionData(corrId, insuranceAppId);

    if (response.success) {
        return responseBuilder.Ok(res, response.status);
    }

    const errorResponse = response as FailedGetCurrentVoiceEventStatusResponse;

    return handleSignatureApiError(errorResponse.errorBody, res);
};

```
<!-- CODESCAN_FILE_END -->

---

### 9. `InsuranceApp/src/eventhub/EntityStateHubProducer.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/eventhub/EntityStateHubProducer.ts" type=".ts" size="221" lines="6" chars="221" startLine="1150" endLine="1159" -->
```ts
import { ConfigBasedEventHubProducer } from 'cmfg-dlx-common';

const entityStateHubProducer = new ConfigBasedEventHubProducer('EH_ENTITY_STATE_ENDPOINT', "EH_ENTITY_STATE_NAME');

export { entityStateHubProducer };

```
<!-- CODESCAN_FILE_END -->

---

### 10. `InsuranceApp/src/events/handlers/__test__/InsuranceFormCreated.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/__test__/InsuranceFormCreated.test.ts" type=".ts" size="4127" lines="113" chars="4127" startLine="1165" endLine="1281" -->
```ts
import { jest } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';
import { microserviceaxios } from '../../utils/MicroserviceAxios.js';
import type { createSqiProcessor as CreateSqlProcessor } from '../../../utils/SqlProcessorFactory.js';

const mockSelect = jest
    .fn()
    .mockResolvedValueOnce([`testing'l) // insuranceAppList
    .mockResolvedValue([1); // insuranceFormList
const mockInsert = jest.fn();
const mockExecuteQueryAsync = jest.fn();
const mockSqlProcessor = {
    select: mockSelect,
    insert: mockInsert,
    update: jest.fn(),
    executeQueryAsync: mockExecuteQueryAsync,
};
const mockcreatesqlProcessor = jest.fn() => mocksqlProcessor) as jest.MockedFunction<CreateSqlProcessor>;

jest.unstable_mockModule('../../../utils/SqlProcessorFactory.js', () => ({
    createSqlProcessor: mockCreateSqlProcessor,
}));

const { insuranceFormCreatedEventHandler } = await import('../InsuranceFormCreated.js');

describe('InsuranceFormcreatedEventHandler', () => {
    const baseMessage = {
        body: {
            correlationId: 'corr-id-123',
            dlxJwt: 'fake-jwt',
            tenantSchema: 'TTRUSTAGE',
            payload: {
                formId: 'form123',
                recordState: 'active',
                coreProductId: 'core123',
                tenantId: 'trustage',
                formTemplateType: 'DIX-DTC',
            },
        },
    };

    afterEach(() => {
        jest.clearAllMocks();
    });

    it('should skip processing if recordState is not active or draft', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);
        message.body.payload.recordState = 'archived';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledWith(
            `S{message.body.correlationId} - Handling event LoanForm.Created',
            expect.objectContaining({ correlationId: 'corr-id-123' })
        );
        expect(mockSelect).not.toHaveBeenCalled();
    });

    it('should skip processing if tenant is not TRUSTAGE', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.tenantSchema = 'TNOTTRUSTAGE';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledWith(
            'Ignore form for non-TruStage tenant'.
            expect.objectContaining({ schema: 'TNOTTRUSTAGE' })
        );
    });

    it('should skip processing if formTemplateType is not for insurance', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.payload.formTemplateType = 'OTHER-TEMPLATE';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledWith(
            'InsuranceFormCreatedEventHandler - form is not for an insurance product',
            expect.objectContaining({ correlationId: 'corr-id-123' })
        );
    });

    it('should log an error if application template already exists', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);
        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.error).toHaveBeenCalledWith(
            expect.stringContaining('Insurance application template already exists')
        );
    });

    it('should process and insert templates when all validations pass', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);

        microserviceAxios.get = jest.fn().mockResolvedValue({
            payload: {
                specificationJSON: JSON.stringify({
                    sections: [],
                    progress: { sectionCount: 1, segmentCount: 1 },
                }),
                formId: 'form123',
                businessRulesJSON: '{}',
                metadataJSON: '{}',
            },
        });

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(mockInsert).toHaveBeenCalled();
        expect(mockExecuteQueryAsync).toHaveBeenCalledTimes(1): // for app template
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 11. `InsuranceApp/src/events/handlers/__test__/InsuranceFormUpdated.test.ts`
<!-- CODESCAN_FILE_START -->
<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/__test__/InsuranceFormUpdated.test.ts" type=".ts" size="2154" lines="70" chars="2154" startLine="1287" endLine="1360" -->
```ts
const mockUpdate = jest.fn();

jest.unstable_mockModule('cmfg-dlx-common', () =>(f
    SQLProcessor: jest.fn().mockImplementation(() => ({
        update: mockUpdate,
    })],
    logger: {
        debug: jest.fn(),
        info: jest.fn().
        error: jest.fn(),
    },
}));

const { insuranceFormUpdatedEventHandler } = await import('../InsuranceFormUpdated.js');

describe('InsuranceFormupdatedEventHandler', (() => {
    beforeEach(() => {
        1 jest.clearAllMocks();
        mockUpdate.mockReset();
    });

    const baseMessage = {
        body: {
            correlationId: 'test-corr-id',
            dlxJwt: 'fake-jwt',
            tenantSchema: 'TTRUSTAGE',
            payload: {
                formId: 'form-123',
                coreProductId: 'core-prod-id',
                tenantId: 'trustage-tenant-id',
                formTemplateType: 'DIX-DTC',
            },
        },
    };

    it('should skip processing if formTemplateType is not insurance-related', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);
        message.body.payload.formTemplateType = 'NON-INSURANCE';

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).not.toHaveBeenCalled();
    });

    it('should skip processing if tenantSchema is not TRUSTAGE', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);
        message.body.tenantSchema = 'TSOMEOTHERTENANT';

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).not.toHaveBeenCalled();
    });

    it('should update the insurance form when conditions are met', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage);

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).toHaveBeenCalledTimes(1);
        expect(mockUpdate).toHaveBeenCalledWith(
            expect.objectContaining({
                Insurance_Form_ID: 'form-123',
            }],
            { Insurance_Form_ID: 'form-123' },
            'Insurance_Form_Reference_tb',
            'TTRUSTAGE'
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 12. `InsuranceApp/src/events/handlers/CoreProductCreated.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/CoreProductCreated.ts" type=".ts" size="2498" lines="64" chars="2498" startLine="1366" endLine="1433" -->
```ts
import type { ServiceBusMessage } from '@azure/service-bus';
import type { EventHandler, Message } from 'cmfg-dlx-common';
import { logger, SQLProcessor } from 'cmfg-dlx-common';
import type { CoreProduct } from '../models/CoreProduct.js';
imPort + CoreProductMap, DBCoreProduct + from '..(models/CoreProduct.is':

/**
 * Handler for CoreProduct.Created event
 *
 * @class CoreProductCreatedEventHandler
 * @implements {EventHandler}
 */
class CoreProductCreatedEventHandler implements EventHandler {
    public dlxEventType = 'CoreProduct.Created';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        logger.debug(`Handling event ${this.dlxEventType}`);
        const body: Message<CoreProduct> = message.body as Message<CoreProduct>;
        const coreProduct = new CoreProductMap();
        const mapped = coreProduct.parseJSONToDB(body.payload);
        const sqlProcessor = new SQLProcessor();
        const accountAppList: DBCoreProduct[] = await sqlProcessor.select<DBCoreProduct>(
            { Product_ID: body.payload.id },
            new DBCoreProduct(),
            "Product_Reference_tb'.
            body.tenantSchema
        );

        // DLI:
        // only process "TruStage" or "DLI" products
        if (body?.payload?.category !== 'Trustage' && body?.payload?.category != 'DLI') {
            logger.debug("Ignore product with category not set to 'TruStage' or 'DLI"", {
                category: body?.payload?.category.
            });
            return Promise.resolve();
        }

        // for now, ignore data for tenants other than "TRUSTAGE"
        if (body?.tenantSchema?.toUpperCase() !== 'TTRUSTAGE') {
            logger.debug('Ignore product for non-TruStage tenant', { schema: body?.tenantSchema});
            return Promise.resolve();
        }

        logger.info(`Event - ${this.dlxEventType}: new product with category `${body?.payload?.category}"", {
            category: body?.payload?.category.
        });

        if (accountAppList.length >= 0) {
            await sqlProcessor.update(
                mapped,
                { Product_ID: body.payload.id },
                "Product_Reference_tb'.
                body.tenantSchema
            );
            return Promise.resolve();
        }
        await sqlProcessor.insert(mapped, 'Product_Reference_tb', body.tenantSchema);

        return Promise.resolve();
    };
}

export const coreProductCreatedEventHandler = new CoreProductCreatedEventHandler();

```
<!-- CODESCAN_FILE_END -->

---

### 13. `InsuranceApp/src/events/handlers/CoreProductUpdated.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/CoreProductUpdated.ts" type=".ts" size="1269" lines="30" chars="1269" startLine="1439" endLine="1472" -->
```ts
import type { ServiceBusMessage } from '@azure/service-bus';
import type { EventHandler, Message } from 'cmfg-dlx-common';
import { logger, SQLProcessor } from 'cmfg-dlx-common';
import type { CoreProduct } from '../models/CoreProduct.js';
import { CoreProductMap } from '../models/CoreProduct.js';

/**
 * Handler for CoreProduct.Updated event
 *
 * @class CoreProductUpdatedEventHandler
 * @implements {EventHandler}
 */
class CoreProductUpdatedEventHandler implements EventHandler {
    public dlxEventType = 'CoreProduct.Updated';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body: Message<CoreProduct> = message.body as Message<CoreProduct>;
        const coreProduct = new CoreProductMap();
        const mapped = coreProduct.parseJSONToDB(body.payload);
        const sqlProcessor = new SQLProcessor();
        await sqlProcessor.update(mapped, { Product_ID: mapped.Product_ID }, "Product_Reference_tb', body.tenantSchema);

        Il we don't really need to know about updates.  we'll see them when we read the productinfo.
        logger.debug(`Ignoring  event ${this.dlxEventType}`);
        return Promise.resolve();
    };
}

export const coreProductUpdatedEventHandler = new CoreProductUpdatedEventHandler();

```
<!-- CODESCAN_FILE_END -->

---

### 14. `InsuranceApp/src/events/handlers/InsuranceAppStartedEventHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/InsuranceAppStartedEventHandler.ts" type=".ts" size="4051" lines="85" chars="4051" startLine="1478" endLine="1566" -->
```ts
import type { ServiceBusMessage } from '@azure/service-bus';
import { logger } from 'cmfg-dlx-common';
import type { EventHandler } from 'cmfg-dlx-common';
import { EVENT_TYPE_INSURANCE_APP_STARTED } from '../../models/eventHub/EventTypes.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import * as insuranceAppControllerUtils from '../../utils/InsuranceAppControllerUtils.js';
import { ipaApiClient } from '../../utils/InsuranceProviderAdapterApiClient.js';

Il make sure you register for the event types in the filter.  Example:
// https://portal.azure.com/#@cuUNAMUTUAL.onmicrosoft.com/resource/subscriptions/4d937480-7854-488b-91bd-d93964db9c24/resourceGroups/RG-CMFG-D02-DLX/providers/Microsoft.ServiceBus/namespaces/sb-cmfg-dO2-dlx/topics/entity-state-topic/subscriptions/entitystate-insuranceapp/overview
//

class InsuranceAppStartedEventHandler implements EventHandler {
    public dlxEventType = EVENT_TYPE_INSURANCE_APP_STARTED;

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body = message.body as any;

        const corrId = body?.correlationId;
        const tenantSchema = body?.tenantSchema;

        const tenantId = body?.payload?.tenantId;
        const insuranceAppId = body?.payload?.ficusInsuranceAppId;
        const redirectId = body?.payload?.redirectId;
        const partnerContractNumber = body?.payload?.partnerContractNumber;

        const logData: Record<string, unknown> = {
            correlationId: corrId,
            tenantId.
            tenantSchema,
            insuranceAppId,
            redirectId,
            partnerContractNumber,
        };

        logger.info(`Event - ${this.dlxEventType}`, logData);

        // read the application
        try {
            const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
                corrId,
                tenantSchema,
                insuranceAppId,
                tenantId,
                logData
            );
            if (undefined !== insuranceApp) {
                // build a map of the existing insurance application data fields
                inurancepponoFromInuranepDataFeld
                    corrId,
                    insuranceApp
                );
                logger.info(`Event: ${this.dlxEventType} found application`, {
                    dataFieldCnt: dataFieldsMap.size,
                    ...logData,
                });

                // send data to CAS v2
                await ipaApiClient.updateBeneficiaries(insuranceApp, dataFieldsMap, corrId, logData);
                await ipaApiClient.updateUnderwriting(insuranceApp, dataFieldsMap, corrId, logData);
                await ipaApiClient.updateInsuredInfo(insuranceApp, dataFieldsMap, corrId, logData);
                // not in Start-App await ipaApiClient.updateBilling(insuranceApp.dataFieldsMap, corrId, logData);

                // if needed, save the insurance application updates
                // const now = moment(new Date().format("Y-MM-DDTH:mm:ss.SSSZ");
                // insuranceApp.lastUpdatedDate = now;
                // // reattach data fields to insurance application
                // insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);
                // const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, tenantSchema, insuranceApp, null, now);
                // if (cnt !== 1) {
                //   logger.error(`ERROR -  Cannot update Insurance Application`, logData);

            else {
                logger.warn(`WARN - Event: ${this.dlxEventType} unable to retrieve insurance application`, logData);
            }
        } catch (err) {
            logger.error(`ERROR - Event: ${this.dlxEventType}, ${err.message}`, logData);
        }

        return Promise.resolve();
    };
}

export const insuranceAppStartedEventHandler = new InsuranceAppStartedEventHandler();

```
<!-- CODESCAN_FILE_END -->

---
## 15. 'InsuranceApp/src/events/handlers/InsuranceFormcreated.ts'
### 15. `InsuranceApp/src/events/handlers/InsuranceFormCreated.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/InsuranceFormCreated.ts" type=".ts" size="12548" lines="244" chars="12548" startLine="1572" endLine="1819" -->
```ts
import type { ServiceBusMessage } from '@azure/service-bus';
import { logger } from 'cmfg-dlx-common';
import type { EventHandler, Message } from 'cmfg-dlx-common';

import {( DBInsuranceApplicationSegmentTemplate } from '../models/InsuranceApplicationSegmentTemplate.js';
import type { InsuranceApplicationTemplate } from '../models/InsuranceApplicationTemplate.js';:
import {
    InsuranceApplicationTemplateMap,
    DBInsuranceApplicationTemplate.
} from '../models/InsuranceApplicationTemplate.js';
import type { DBInsuranceFormInterface, InsuranceForm } from '../models/InsuranceForm.js';
import { InsuranceFormMap, DBInsuranceForm } from '../models/InsuranceForm.js';
import type { InsuranceFormResponse } from '../models/InsuranceFormResponse.js';
import { microserviceAxios } from '../utils/MicroserviceAxios.js';
import { createSqlProcessor } from '../../utils/SqlProcessorFactory.js';

/**
 * Makes JSON safe to use inside sql by replacing single quotes
 */
const cleanJSON = (json: string): string => json?.replace(/'/g, "**");

class InsuranceFormCreatedEventHandler implements EventHandler {
    public dlxEventType = 'LoanForm.Created';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const formBody: Message<InsuranceForm> = Object.create(
            message.body as Record<string, number | string>
        ) as Message<InsuranceForm>;
        const corrId = formBody.correlationId;
        const identifiers = {
            correlationId: corrId,
            insuranceFormId: formBody.payload.formId,
        };
        logger.debug(`${formBody.correlationId} - Handling event ${this.dlxEventType}`, {
            ...identifiers,
        });

        // extract key values from event payload
        const { recordState, coreProductId, tenantId, formTemplateType } = formBody.payload;
        if (!['active', 'draft'].includes(recordState?.toLowerCase())) {
            return Promise.resolve();
        }

        // for now, ignore data for tenants other than "TRUSTAGE"
        if (formBody?.tenantSchema?.toUpperCase() !== 'TTRUSTAGE') {
            logger.debug('Ignore form for non-TruStage tenant', {
                tenantId,
                schema: formBody?.tenantSchema,
                coreProductId,
                ...identifiers,
            });
            return Promise.resolve();
        }

        const isInsuranceFormm =
            formTemplateType?.toUpperCase() === 'DIX-DTC' || formTemplateType?.toUpperCase() === 'DIX-AA';
        if (lisInsuranceFormm) {
            logger.debug('InsuranceFormCreatedEventHandler - form is not for an insurance
                ...identifiers,
                recordState,
                coreProductId,
                tenantId,
            });
            return Promise.resolve();
        }

        logger.info(`Handling event ${this.dlxEventType} - form for insurance product`, {
            ...identifiers,
            recordState,
            coreProductId,
            tenantId.
        });

        const sqlProcessor = createSqlProcessor();
        const insuranceAppList: DBInsuranceApplicationTemplate[] =
            await sqlProcessor.select<DBInsuranceApplicationTemplate>(
                { Insurance_Form_ID: formBody.payload.formId },
                new DBInsuranceApplicationTemplate(),
                'Insurance_Application_Template_tb',
                formBody.tenantSchema
            );

        if (insuranceAppList.length > 0) {
            logger.error(
                `ERROR - ${formBody.correlationId} - ${this.dlxEventType} - ${formBody.payload.formId} - Insurance application template already exists`
            );
            return Promise.resolve();
        }

        const headers: Record<string, string> = {
            'Authorization': `Bearer ${formBody.dlxJwt}`,
            'Content-Type': 'application/json',
            'X-Correlation-Id': formBody.correlationId.
            'X-CONTRACT-ID': formBody.tenantSchema.substring(1), /I remove the leading T
        };

        if (formBody.payload.tenantId) {
            headers['X-TENANT-ID'] = formBody.payload.tenantId;
        }

        const getBaseUrl =

        const insuranceForm = await microserviceAxios.get<InsuranceFormResponse>(
            `${getBaseUrl}/internal/loan-forms/${formBody.payload.formId} .
            headers
        );

        const specJSON = JSON.parse(insuranceForm.payload.specificationJSON);

        const appBody: Message<InsuranceApplicationTemplate> = Object.create(
            message.body as Record<string, number | string>
        ) as Message<InsuranceApplicationTemplate>;
        const insuranceFormMap = new InsuranceFormMap();
        const mappedInsuranceForm = insuranceFormMap.parseJSONToDB(formBody.payload);

        const insuranceFormList: DBInsuranceFormInterface[] = await sqlProcessor.select<DBInsuranceFormInterface>(
            { Insurance_Form_ID: formBody.payload.formId },
            new DBInsuranceForm(),
            'Insurance_Form_Reference_tb',
            formBody.tenantSchema
        );
        if (insuranceFormList.length === 0) {
            await sqlProcessor.insert(mappedInsuranceForm, 'Insurance_Form_Reference_tb', formBody.tenantSchema);
        } else {
            await sqlProcessor.update(
                mappedInsuranceForm,
                { Insurance_Form_ID: formBody.payload.formId },
                'Insurance_Form_Reference_tb'.
                formBody.tenantSchema
            );
        }

        const insuranceAppMap = new InsuranceApplicationTemplateMap();
        const mappedInsuranceAppTemplate = insuranceAppMap.parseJSONToDB(appBody.payload);

        mappedInsuranceAppTemplate.Created_By = 'InsuranceAppTemplateService';
        mappedInsuranceAppTemplate.Insurance_Form_Business_Rules_JSON = cleanJSON(
            insuranceForm.payload.businessRulesJSON
        );
        mappedInsuranceAppTemplate.Insurance_Form_Metadata_JSON =cleanJSON(insuranceForm.payload.metadataJSON);
        mappedInsuranceAppTemplate.Insurance_Form_Specification_JSON = cleanJSON(
            insuranceForm.payload.specificationJSON
        );
        mappedInsuranceAppTemplate.Insurance_Form_ID =insuranceForm.payload.formId?.toLowerCase();
        mappedInsuranceAppTemplate.Sections_Count = specJSON.progress.sectionCount;
        mappedInsuranceAppTemplate.Segments_Count = specJSON.progress.segmentCount;
        mappedInsuranceAppTemplate.Progress_JSON = cleanJSON(JSON.stringify(specJSON.progress));

        let requiredSectionsCount = 0;
        let requiredSegmentsCount = 0;

        const dataFields = [1;
        let segmentsToCreate: DBInsuranceApplicationSegmentTemplate[] = [];

        // eslint-disable-next-line no-restricted-syntax
        for (const section of specJSON.sections) {
            if (section.required) {
                requiredSectionsCount += 1;
            }

            const sectionNumber = section.presentationOrder;
            // eslint-disable-next-line no-restricted-syntax
            for (const segment of section.segments) {
                if (segment.required) {
                    requiredSegmentsCount += 1;
                }

                const segmentTemplate = new DBInsuranceApplicationSegmentTemplate();

                segmentTemplate.Segment_JSON = cleanJSON(JSON.stringify(segment);
                segmentTemplate.Section_Number = sectionNumber;
                segmentTemplate.Segment_Number = segment.presentationOrder;
                segmentTemplate.Segment_Code = segment.segmentCode;
                segmentTemplate.Progress_Item_Code = segment.progressItemCode;
                segmentTemplate.Indicator_Hidden = segment.hidden ? 1 : O;
                segmentTemplate.Indicator_Required = segment.required ? 1 : 0;
                segmentTemplate.Indicator_Ccompleted = segment.isComplete ? 1 : 0;
                segmentTemplate.Confirmation_Exposition_JSON =cleanJSON(JSON.stringify(segment.postExposition ?? []);:
                segmentTemplate.Created_By = 'InsuranceAppTemplateService';

                // eslint-disable-next-line no-restricted-syntax
                for (const fieldGroup of segment.fieldGroups) {
                    // eslint-disable-next-line no-restricted-syntax
                    for (const dataField of fieldGroup.dataFields) {
                        const { fieldCode } = dataField;
                        dataFields.push({
                            FieldCode: fieldCode,
                            Value: dataField.value,
                        });
                    }
                }

                segmentsToCreate = [...segmentsToCreate, segmentTemplate]:
            }
        }

        mappedInsuranceAppTemplate.Sections_Required = requiredSectionsCount;
        mappedInsuranceAppTemplate.Segments_Required = requiredSegmentsCount;
        mappedInsuranceAppTemplate.Insurance_App_Data_Values =cleanJSON(JSON.stringify(dataFields);

        try {
            const insuranceApplicationTemplateQuery = `Insert INTO ${appBody.tenantSchema}.Insurance_Application_Template_tb
            (Insurance_Form_ID, Insurance_Form_Metadata_JSON,
      VALUES (`${mappedInsuranceAppTemplate.Insurance_Form_ID}`.N`${mappedInsuranceAppTemplate.Insurance_Form_Metadata_JSON}`, N`${mappedInsuranceAppTemplate.Insurance_Form_Business_Rules_JSON}`, N`${mappedInsuranceAppTemplate.Insurance_Form_Specification_JSON}`, N`${mappedInsuranceAppTemplate.Insurance_App_Data_Values}`, N`${mappedInsuranceAppTemplate.Progress_JSON}`, `${mappedInsuranceAppTemplate.Sections_Count}`, `${mappedInsuranceAppTemplate.Sections_Required}`, `${mappedInsuranceAppTemplate.Segments_Count}`, `${mappedInsuranceAppTemplate.Segments_Required}`, `${mappedInsuranceAppTemplate.Created_By}`, NULL)":
            await sqlProcessor.executeQueryAsync(insuranceApplicationTemplateQuery, mappedInsuranceAppTemplate);
        } catch (error: unknown) {
            logger.error(
                `ERROR - ${formBody.correlationId} - Handling event ${this.dlxEventType} -Failed to insert template into Insurance_Application_Template_tb`
            );
            return Promise.reject(error);
        }

        const [createdTemplate]: DBInsuranceApplicationTemplate[] =
            await sqlProcessor.select<DBInsuranceApplicationTemplate>(
                { Insurance_Form_ID: insuranceForm.payload.formId },
                new DBInsuranceApplicationTemplate(),
                'Insurance_Application_Template_tb',
                appBody.tenantSchema
            );

        logger.debug(
            `${formBody.correlationId} - Handling event ${this.dlxEventType} - Inserting segments into Insurance_Application_Template_tb`
        );
        try {
            for (let i = O; i < segmentsToCreate.length; i++) {
                const segmentTemplate = segmentsToCreate[i];
                const segmentTemplateQuery = `INSERT INTO ${appBody.tenantSchema}.Insurance_Application_Segment_Template_tb
              (Created_By, Indicator_Completed, Indicator_Hidden, Indicator_Required, Insurance_App_Template_ID, Progress_Item_Code, Section_Number, Segment_Code, Segment_JSON, Confirmation_Exposition_JSON, Segment_Number, Updated_By)
        VALUES (`${segmentTemplate.Created_By}`, ${segmentTemplate.Indicator_Completed}, ${segmentTemplate.Indicator_Hidden}, ${segmentTemplate.Indicator_Required}, `${createdTemplate.Insurance_App_Template_ID}`, `${segmentTemplate.Progress_Item_Code}`, ${segmentTemplate.Section_Number}, `${segmentTemplate.Segment_Code}`, N`${segmentTemplate.Segment_JSON}`, N`${segmentTemplate.Confirmation_Exposition_JSON}`, ${segmentTemplate.Segment_Number}, `${segmentTemplate.Updated_By}`)';
                // eslint-disable-next-line no-await-in-loop
                await sqlProcessor.executeQueryAsync(segmentTemplateQuery, segmentTemplate);
            }
        } catch {
            logger.error(
                `ERROR - ${formBody.correlationId} - Handling event ${this.dlxEventType} -Failed to insert segments into Insurance_Application_Segment_Template_tb`
            );
        }

        return Promise.resolve();
    };
}

export const insuranceFormCreatedEventHandler = new InsuranceFormCreatedEventHandler();

```
<!-- CODESCAN_FILE_END -->

---

### 16. `InsuranceApp/src/events/handlers/InsuranceFormUpdated.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/handlers/InsuranceFormUpdated.ts" type=".ts" size="2565" lines="68" chars="2565" startLine="1825" endLine="1896" -->
```ts
import type { ServiceBusMessage } from '@azure/service-bus';
import { logger, SQLProcessor } from 'cmfg-dlx-common';
import type { EventHandler, Message } from 'cmfg-dlx-common';

import type { InsuranceForm } from '../models/InsuranceForm.js';
import { InsuranceFormMap } from '../models/InsuranceForm.js';

class InsuranceFormUpdatedEventHandler implements EventHandler {
    public dlxEventType = 'LoanForm.Updated';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body: Message<InsuranceForm> = message.body as Message<InsuranceForm>;

        const formBody: Message<InsuranceForm> = Object.create(
            message.body as Record<string, number | string>
        ) as Message<InsuranceForm>;
        const corrId = formBody.correlationId;
        const identifiers = {
            correlationId: corrId,
            insuranceFormId: formBody.payload.formId,
        };
        const { coreProductId, tenantId, formTemplateType } = formBody.payload;

        const isInsuranceFormm =
            formTemplateType?.toUpperCase() === 'DIX-DTC' || formTemplateType?.toUpperCase() === 'DIX-AA';
        if (lisInsuranceFormm) {
            logger.debug('InsuranceFormUpdatedEventHandler - form is not for an insurance product',{
                ...identifiers,
                coreProductId,
                tenantId,
            });
            return Promise.resolve();
        }

        // for now, ignore data for tenants other than "TRUSTAGE"
        if (formBody?.tenantSchema?.toUpperCase() !== 'TTRUSTAGE') {
            logger.debug('InsuranceFormUpdatedEventHandler - ignore form for non-TruStage tenant', {
                tenantId,
                schema: formBody?.tenantSchema,
                coreProductId,
                 ...identifiers,
            });
            return Promise.resolve();
        }

        logger.info(`Handling event ${this.dlxEventType}`, {
             ...identifiers,
            schema: formBody?.tenantSchema,
            coreProductId,
            tenantId.
        });

        const insuranceForm = new InsuranceFormMap();
        const mapped = insuranceForm.parseJSONToDB(body.payload);
        const sqlProcessor = new SQLProcessor();
        await sqlProcessor.update(
            mapped,
            { Insurance_Form_ID: mapped.Insurance_Form_ID },
            'Insurance_Form_Reference_tb',
            body.tenantSchema
        );

        return Promise.resolve();
    };
}

export const insuranceFormUpdatedEventHandler = new InsuranceFormUpdatedEventHandler();

```
<!-- CODESCAN_FILE_END -->

---

### 17. `InsuranceApp/src/events/models/__test__/InsuranceApplicationSegmentTemplate.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/__test__/InsuranceApplicationSegmentTemplate.test.ts" type=".ts" size="426" lines="14" chars="426" startLine="1902" endLine="1919" -->
```ts
import { DBInsuranceApplicationSegmentTemplate } from '../InsuranceApplicationSegmentTemplate.js';

describe('InsuranceApplicationSegmentTemplate Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create template', async () => {
        const template = new DBInsuranceApplicationSegmentTemplate();

        expect(template.Created_By).toBe('InsuranceAppTemplateService');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 18. `InsuranceApp/src/events/models/__test__/InsuranceApplicationTemplate.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/__test__/InsuranceApplicationTemplate.test.ts" type=".ts" size="2494" lines="69" chars="2494" startLine="1925" endLine="1997" -->
```ts
import { DBInsuranceApplicationTemplate, InsuranceApplicationTemplateMap } from '../InsuranceApplicationTemplate.js';
import type { InsuranceApplicationTemplate } from '../InsuranceApplicationTemplate.js';

describe('InsuranceApplicationTemplate Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create template', async () => {
        const template = new DBInsuranceApplicationTemplate();

        expect(template.Created_By).toBe("");
    });

    test('parseJSONToDB', async () => {
        const json = {} as InsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const db = map.parseJSONToDB(json);

        expect(db.Insurance_App_Data_Values).toBe('');
    });

    test('parseJSONToDB with values', async () => {
        const json = {
            templateId: '12',
            formId: '50',
            metadataJson: '{}',
            businessRulesJson: '{}',
            specificationJson: '{}',
        } as InsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const db = map.parseJSONToDB(json);

        expect(db.Insurance_App_Template_ID).toBe('12');
        expect(db.Insurance_Form_ID).toBe('50');
        expect(db.Insurance_Form_Metadata_JSON).toBe('{}');
        expect(db.Insurance_Form_Business_Rules_JSON).toBe('{}');
        expect(db.Insurance_Form_Specification_JSON).toBe('{}');
        expect(db.Insurance_App_Data_Values).toBe('');
    });

    test('parseDBToJSON', async () => {
        const db = {} as DBInsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const json = map.parseDBToJSON(db);

        expect(json.recordState).toBe('");
    });

    test('parseDBToJSON with values', async () => {
        const db = {
            Insurance_Form_ID:'41',
            Insurance_App_Template_ID: '12',
            Insurance_Form_Metadata_JSON: null,
            Insurance_Form_Business_Rules_JSON: null,
            Insurance_Form_Specification_SON: '({}',
        } as DBInsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const json = map.parseDBToJSON(db);

        expect(json.formId).toBe('41');
        expect(json.templateId).toBe('12');
        expect(json.metadataJson).toBe('");
        expect(json.businessRulesJson).toBe(*");
        expect(json.specificationJson).toBe('{{');
        expect(json.recordState).toBe('");
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 19. `InsuranceApp/src/events/models/__test__/InsuranceForm.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/__test__/InsuranceForm.test.ts" type=".ts" size="2054" lines="67" chars="2054" startLine="2003" endLine="2073" -->
   e=".ts" size="2054" lines="67" chars="2054" startLine="2003" endLine="2073" -->
   ts
import type { InsuranceForm, DBInsuranceFormInterface } from '../InsuranceForm.js';

describe('InsuranceForm Test Cases', () => {
    afterEach(() =>{
        jest.clearAllMocks():
    });

    test('create form', async () => {
        const form = new DBInsuranceForm():

        expect(form.Insurance_Form_ID).toBe(*");
    });

    test('parseJSONToDB', async () => {
        const json = { formId: '12' } as InsuranceForm;
        const map = new InsuranceFormMap();
        const db = map.parseJSONToDB(json):

        expect(db.Insurance_Form_ID).toBe('12');
    });

    test('parseJSONToDB with values', async () => {
        const json = {
            formId:'21',
            recordState: 'Active',
            name: 'Test',
            description: 'Test Form',
            version: 3,
            versionDescription: 'Updated 7-4-24',
            tenantId: '1234',
            coreProductId: '4321',
        } as InsuranceForm;
        const map = new InsuranceFormMap():
        const db = map.parseJSONToDB(json):

        expect(db.Insurance_Form_ID).toBe('21');
    });

    test('parseDBToJSON', async () => {
        const db = { Insurance_Form_ID: '13' } as DBInsuranceFormInterface;
        const map = new InsuranceFormMap();
        const json = map.parseDBToJSON(db):

        expect(json.formId).toBe('13');
        expect(json.version).toBe(1);
    });

    test('parseDBToJSON with values', async () => {
        const db = {
            Insurance_Form_ID:'31',
            Insurance_Form_Record_State: 'Active',
            Form_Name: 'Test',
            Form_Description: 'Test Form'.
            Form_Version: 4,
            Form_Version_Description: 'POC'.
            Tenant_ID:'1234',
            Form_Core_Product_ID: '4321',
        } as DBInsuranceFormInterface;
        const map = new InsuranceFormMap();
        const json = map.parseDBToJSON(db):

        expect(json.formId).toBe('31');
        expect(json.version).toBe(4);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 20. `InsuranceApp/src/events/models/__test__/InsuranceFormResponse.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/__test__/InsuranceFormResponse.test.ts" type=".ts" size="433" lines="15" chars="433" startLine="2079" endLine="2097" -->
```ts
import type { InsuranceFormResponse } from '../InsuranceFormResponse.js';

describe('InsuranceFormResponse Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create response', async () => {
        const response = { result: 20O, payload: { formId: '12' } } as InsuranceFormResponse;

        expect(response.result).toBe(200);
        expect(response.payload.formId).toBe('12');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 21. `InsuranceApp/src/events/models/CoreProduct.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/CoreProduct.ts" type=".ts" size="3801" lines="104" chars="3801" startLine="2103" endLine="2210" -->
```ts
/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface CoreProduct {
    id: string;
    tenantId: string;
    recordState: string;
    templateId: string;
    name: string | null;
    description: string | null;
    category: string | null;
    type: string | null;
    subtype: string | null;
    version: number | null;
    versionDescription: string | null;
    applicationIdleDuration: number | null;
    applicationExpiryDuration: number | null;
}

export class DBCoreProduct {
    Product_ID: string;

    Tenant_ID: string;

    Product_Record_State: string;

    Product_Template_ID: string;

    Product_Name: string | null;

    Product_Description: string | null;

    Product_Category: string | null;

    Product_Type: string | null;

    Product_SubType: string | null;

    Product_Version: number | null;

    Product_Version_Description: string | null;

    Product_App_Idle_Duration: number | null;

    Product_App_Expiry_Duration: number | null;

    constructor() {
        this.Product_ID = *";
        this.Tenant_ID = *";
        this.Product_Record_State = '";
        this.Product_Template_ID = '";
        this.Product_Name = *";
        this.Product_Description = *";
        this.Product_Category = '";
        this.Product_Type = '";
        this.Product_SubType = *";
        this.Product_Version = 1;
        this.Product_Version_Description = *';
        this.Product_App_Idle_Duration = null;
        this.Product_App_Expiry_Duration = null;
    }
}

export class CoreProductMap implements DBMap<CoreProduct, DBCoreProduct> {
    public parseJSONToDB(coreProduct: CoreProduct): DBCoreProduct {
        return {
            Product_ID: coreProduct.id,
            Tenant_ID: coreProduct.tenantId.
            Product_Record_State: coreProduct.recordState,
            Product_Template_ID: coreProduct.templateId,
            Product_Name: coreProduct.name =-- undefined ? null : coreProduct.name,
            Product_Description: coreProduct.description === undefined ? null : coreProduct.description,
            Product_Category: coreProduct.category === undefined ? null : coreProduct.category.
            Product_Type: coreProduct.type === undefined ? null : coreProduct.type,
            Product_SubType: coreProduct.subtype === undefined ? null : coreProduct.subtype,
            Product_Version: coreProduct.version === undefined ? null : coreProduct.version,
            Product_Version_Description:
                coreProduct.versionDescription === undefined ? null : coreProduct.versionDescription,
            Product_App_Idle_Duration:
                coreProduct.applicationIdleDuration === undefined ? null : coreProduct.applicationIdleDuration,
            Product_App_Expiry_Duration:
                coreProduct.applicationExpiryDuration === undefined ? null : coreProduct.applicationExpiryDuration,
        };
    }

    public parseDBToJSON(dbCoreProduct: DBCoreProduct): CoreProduct {
        return {
            id: dbCoreProduct.Product_ID,
            tenantId: dbCoreProduct.Tenant_ID.
            templateId: dbCoreProduct.Product_Template_ID,
            recordState: dbCoreProduct.Product_Record_State,
            name: dbCoreProduct.Product_Name,
            description: dbCoreProduct.Product_Description,
            category: dbCoreProduct.Product_Category.
            type: dbCoreProduct.Product_Type,
            subtype: dbCoreProduct.Product_SubType,
            version: dbCoreProduct.Product_Version,
            versionDescription: dbCoreProduct.Product_Version_Description,
            applicationIdleDuration: dbCoreProduct.Product_App_Idle_Duration,
            applicationExpiryDuration: dbCoreProduct.Product_App_Expiry_Duration,
        };
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 22. `InsuranceApp/src/events/models/DBMap.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/DBMap.ts" type=".ts" size="107" lines="5" chars="107" startLine="2216" endLine="2224" -->
```ts
export interface DBMap<J, D> {
    parseJSONToDB: (data: J) => D;
    parseDBToJSON: (data: D) => J;
}

```
<!-- CODESCAN_FILE_END -->

---

### 23. `InsuranceApp/src/events/models/InsuranceApplicationSegmentTemplate.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/InsuranceApplicationSegmentTemplate.ts" type=".ts" size="1875" lines="68" chars="1875" startLine="2230" endLine="2301" -->
```ts
export interface DBInsuranceApplicationSegmentTemplateInterface {
    Segment_ID: string;
    Confirmation Exposition JSON: string | null:
    Create_Date: string;
    Created_By: string | null;
    Indicator_Completed: number;
    Indicator_Hidden: number;
    Indicator_Required: number;
    Last_Updated_Date: string;
    Insurance_App_Template_ID: string | null;
    Progress_Item_Code: string | null;
    Section_Number: number;
    Segment_Code: string;
    Segment_JSON: string;
    Segment_Number: number;
    Updated_By: string | null;
}

export class DBInsuranceApplicationSegmentTemplate implements DBInsuranceApplicationSegmentTemplateInterface {
    Segment_ID: string;

    Confirmation_Exposition_JSON: string | null;

    Create_Date: string;

    Created_By: string | null;

    Indicator_Completed: number;

    Indicator_Hidden: number;

    Indicator_Required: number;

    Last_Updated_Date: string;

    Insurance_App_Template_ID: string | null;

    Progress_Item_Code: string | null;

    Section_Number: number;

    Segment_Code: string;

    Segment_JSON: string;

    Segment_Number: number;

    Updated_By: string | null;

    constructor() {
        this.Segment_ID = *";
        this.Confirmation_Exposition_JSON = '';
        this.Create_Date = new Date().toUTCString();
        this.Created_By = 'InsuranceAppTemplateService';
        this.Indicator_Completed = O;
        this.Indicator_Hidden - O;
        this.Indicator_Required = O;
        this.Last_Updated_Date = new Date().toUTCString();
        this.Insurance_App_Template_ID = '";
        this.Progress_Item_Code = *";
        this.Section_Number = 0;
        this.Segment_Code = '";
        this.Segment_JSON = '";
        this.Segment_Number = 0;
        this.Updated_By = 'InsuranceAppTemplateService';
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 24. `InsuranceApp/src/events/models/InsuranceApplicationTemplate.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/InsuranceApplicationTemplate.ts" type=".ts" size="4231" lines="134" chars="4231" startLine="2307" endLine="2444" -->
```ts
/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface InsuranceApplicationTemplate {
    payloadVersion?: number;
    formId: string;
    recordState: string;
    name: string;
    description: string;
    version: number;
    versionDescription: string;
    tenantId: string:        `
    insuranceFormTemplateId?: string;
    coreProductId: string;
    lastUpdated?: string;
    templateId?: string;
    metadataJson?: string;
    businessRulesJson?: string;
    specificationJson?: string;
}

export interface DBInsuranceApplicationTemplateInterface {
    Insurance_App_Template_ID: string;
    Insurance_Form_ID: string;
    Insurance_Form_Metadata_JSON: string | null;
    Insurance_Form_Business_Rules_JSON: string | null;
    Insurance_Form_Specification_JSON: string;
    Insurance_App_Data_Values: string;
    Progress_JSON: string;
    Sections_Count: number;
    Sections_Required: number;
    Segments_Count: number;
    Segments_Required: number;
    Create_Date: string;
    Last_Updated_Date: string;
    Created_By: string | null;
    Updated_By: string | null;
}

export class DBInsuranceApplicationTemplate implements DBInsuranceApplicationTemplateInterface {
    Insurance_App_Template_ID: string;

    Insurance_Form_ID: string;

    Insurance_Form_Metadata_JSON: string | null;

    Insurance_Form_Business_Rules_JSON: string | null;

    Insurance_Form_Specification_JSON: string;

    Insurance_App_Data_Values: string;

    Progress_JSON: string;

    Sections_Count: number;

    Sections_Required: number;

    Segments_Count: number;

    Segments_Required: number;

    Create_Date: string;

    Last_Updated_Date: string;

    Created_By: string | null;

    Updated_By: string | null;

    constructor() {
        this.Insurance_App_Template_ID = '';
        this.Insurance_Form_ID = *";
        this.Insurance_Form_Metadata_JSOON = ";
        this.Insurance_Form_Business_Rules_JSON = *";
        this.Insurance_Form_Specification_JSON = '';
        this.Insurance_App_Data_Values = '";
        this.Progress_JSON = **;
        this.Sections_Count = 0;
        this.Sections_Required = 0;
        this.Segments_Count = 0;
        this.Segments_Required = 0;
        this.Create_Date - *";
        this.Last_Updated_Date = *";
        this.Created_By = *";
        this.Updated_By = *";
    }
}

export class InsuranceApplicationTemplateMap implements DBMap<
    InsuranceApplicationTemplate.
    DBInsuranceApplicationTemplate

    public parseJSONToDB = (data: InsuranceApplicationTemplate): DBInsuranceApplicationTemplate"
        return {
            Insurance_App_Template_ID: data.templateId ?? '',
            Insurance_Form_ID: data.formId,
            Insurance_Form_Metadata_JSON: data.metadataJson ? data.metadataJson : null,
            Insurance_Form_Business_Rules_JSON: data.businessRulesJson ? data.businessRulesJson: null,
            Insurance_Form_Specification_JSON: data.specificationJson ?? '',
            Insurance_App_Data_Values: '",
            Progress_JSON: *",
            Sections_Count: 0,
            Sections_Required: 0,
            Segments_Count: 0,
            Segments_Required: 0,
            Create_Date: *",
            Last_Updated_Date: '",
            Created_By: **,
            Updated_By: **,
        };
    };

    public parseDBToJSON = (data: DBInsuranceApplicationTemplate): InsuranceApplicationTemplate"v
        return {
            formId: data.Insurance_Form_ID,
            recordState: *",
            name: "".
            description: *",
            version: 1,
            versionDescription: **,
            tenantId: '",
            coreProductId: *",
            lastUpdated: data.Last_Updated_Date,
            templateId: data.Insurance_App_Template_ID.
            metadataJson: data.Insurance_Form_Metadata_JSON === null ? +, : data.Insurance_Form_Metadata_JSON,
            businessRulesJson:
                data.Insurance_Form_Business_Rules__JSON === null ? *- : data.Insurance_Form_Business_Rules__JSoN,
            specificationJson: data.Insurance_Form_Specification_JSON,
            insuranceFormTemplateId: data.Insurance_Form_ID,
        };
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 25. `InsuranceApp/src/events/models/InsuranceForm.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/InsuranceForm.ts" type=".ts" size="3464" lines="102" chars="3464" startLine="2450" endLine="2555" -->
```ts
/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface InsuranceForm {
    payloadVersion?: number;
    formId: string;
    recordState: string;
    name: string;
    description: string;
    version: number;
    versionDescription: string;
    formTemplateType: string;
    tenantId: string;
    insuranceFormTemplateId?: string;
    coreProductId: string;
    lastUpdated?: string;
    templateId?: string;
    metadataJson?: string;
    businessRulesJson?: string;
    specificationJson?: string;
}

export interface DBInsuranceFormInterface {
    Insurance_Form_ID: string;
    Tenant_ID: string;
    Insurance_Form_Record_State: string;
    Form_Name: string | null;
    Form_Description: string | null;
    Form_Version: number | null;
    Form_Version_Description: string | null;
    Form_Template_Type: string | null;
    Form_Core_Product_ID: string | null;
}

export class DBInsuranceForm implements DBInsuranceFormInterface {
    Insurance_Form_ID: string;

    Tenant_ID: string;

    Insurance_Form_Record_State: string;

    Form_Name: string | null;

    Form_Description: string | null;

    Form_Version: number | null;

    Form_Version_Description: string | null;

    Form_Template_Type: string | null;

    Form_Core_Product_ID: string | null;

    constructor() {
        this.Insurance_Form_ID = *";
        this.Tenant_ID = *";
        this.Insurance_Form_Record_State = '";
        this.Form_Name = **;
        this.Form_Description = **;
        this.Form_Template_Type = *";
        this.Form_Version = 1;
        this.Form_Version_Description = *";
        this.Form_Core_Product_ID = '";
    }
}

export class InsuranceFormMap implements DBMap<InsuranceForm, DBInsuranceFormInterface> {
    public parseJSONToDB = (data: InsuranceForm): DBInsuranceFormInterface => {
        return {
            Insurance_Form_ID: data.formId,
            Insurance_Form_Record_State: data.recordState,
            Form_Name: data.name ? data.name : null,
            Form_Description: data.description ? data.description : null,
            Form_Version: data.version ? data.version : null,
            Form_Version_Description: data.versionDescription ? data.versionDescription : null,
            Form_Template_Type: data.formTemplateType ? data.formTemplateType : null,
            Tenant_ID: data.tenantId,
            Form_Core_Product_ID: data.coreProductId ? data.coreProductId : null,
        };
    };

    public parseDBToJSON = (data: DBInsuranceFormInterface): InsuranceForm => {
        return {
            formId: data.Insurance_Form_ID,
            recordState: data.Insurance_Form_Record_State,
            name: data.Form_Name ? data.Form_Name : **.
            description: data.Form_Description ? data.Form_Description : '',
            version: data.Form_Version ? data.Form_Version : 1,
            versionDescription: data.Form_Version_Description ? data.Form_Version_Description : ` `,
            formTemplateType: data.Form_Template_Type ? data.Form_Template_Type : '',
            tenantId: data.Tenant_ID,
            coreProductId: data.Form_Core_Product_ID ? data.Form_Core_Product_ID : '*,
            lastUpdated: undefined,
            templateId: undefined,
            metadataJson: undefined,
            businessRulesJson: undefined,
            specificationJson: undefined,
            insuranceFormTemplateId: undefined,
        };
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 26. `InsuranceApp/src/events/models/InsuranceFormResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/models/InsuranceFormResponse.ts" type=".ts" size="496" lines="19" chars="496" startLine="2561" endLine="2583" -->
```ts
export interface InsuranceFormResponse {
    payload: {
        formId: string;
        tenantId: string;
        insuranceFormTemplateId: string;
        recordState: string;
        name: string;
        description: string;
        version: number;
        versionDescription: string;
        coreProductId: string;
        metadataJSON: string;
        businessRulesJSON: string;
        specificationJSON: string;
        lastUpdated: string;
    };
    result: unknown;
}

```
<!-- CODESCAN_FILE_END -->

---

### 27. `InsuranceApp/src/events/utils/Microserviceaxios.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/events/utils/Microserviceaxios.ts" type=".ts" size="3136" lines="73" chars="3136" startLine="2589" endLine="2665" -->
```ts
/* eslint-disable class-methods-use-this */
import type { AxiosRequestConfig } from 'axios';
import axios from 'axios';
import { logger } from 'cmfg-dlx-common';

class Microserviceaxios {
    private buildOptions = (headers: Record<string, string>): AxiosRequestConfig => {
        return {
            headers,
            responseType: 'json',
            timeout: 5000,
        };
    };

    public get = async <T>(url: string, headers: Record<string, string>): Promise<T> => {
        const data = axios
            -get<T>(url, this.buildOptions(headers))
            .then((res) => {
                logger.debug(`Received ${res.status} status and data $(JSON.stringify(res.data)`);
                return res.data as T;
            }]
            .catch(err) => ({
                logger.error(`Error when hitting ${url} with ${JSON.stringify(err.response.data)}`);
                throw Error(`${err.code} error interacting with integration layer: ${err.message} ${err.stack}`);
            });
        return data;
    };

    // public post = async <T, B>(url: string, headers: Record<string, string>, body?: B I undefined): Promise<T> => {
    //   const data = axios
    //     .post<T>(url, body, this.buildOptions(headers))
    //     .then((res) => {
    //       logger.debug(`Received ${res.status} status and data $(JSoON.stringify(res.data)}`);
    //       return res.data as T;
    //     })
    //     .catch(err) => {
    //       logger.error(`Error when hitting ${url} with ${JSON.stringify(err.response.data)}`);
    //       throw Error(`${err.code} error interacting with integration layer: ${err.message} ${err.stack}`);
    //     });
    //   return data;
    // };

    // public put = async <T, B>(url: string, headers: Record<string, string>, body?: B I undefined): Promise<T> => {
    //   const data = axios
    //     .put<T>(url, body, this.buildOptions(headers))
    //     .then((res) => {
    //       logger.debug(`Received ${res.status} status and data $(JSoON.stringify(res.data)}`);
    //       return res.data as T;
    //     })
    //     .catch((err) => {
    //       logger.error(`Error when hitting ${url} with ${JSON.stringify(err.response.data)}`);
    //       throw Error(`${err.code} error interacting with integration layer: ${err.message} ${err.stack}`);
    //     });
    //   return data;
    // };

    // public delete = async <T>(url: string, headers: Record<string, string>): Promise<T> => {
    //   const data = axios
    //     .delete<T>(url, this.buildOptions(headers))
    //     .then((res) => {
    //       logger.debug(`Received ${res.status} status and data $(JSoON.stringify(res.data)}`);
    //       return res.data as T;
    //     })
    //     .catch(err) => {
    //       logger.error(`Error when hitting ${url} with ${JSON.stringify(err.response.data)}`);
    //       throw Error(`${err.code} error interacting with integration layer: ${err.message} ${err.stack}`);
    //     });
    //   return data;
    // };
}

export const microserviceAxios = new MicroserviceAxios();

```
<!-- CODESCAN_FILE_END -->

---

### 28. `InsuranceApp/src/models/components/Address.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/Address.ts" type=".ts" size="365" lines="22" chars="365" startLine="2671" endLine="2696" -->
```ts
export class Address {
    public line1: string;

    public line2: string | null;

    public line3: string | null;

    public city: string;

    public county: string | null;

    public state: string;

    public postalCode: string;

    public country: string;

    public isPrimary: boolean;

    public monthsAtAddress: number | null;
}

```
<!-- CODESCAN_FILE_END -->

---

### 29. `InsuranceApp/src/models/components/BannerNotification.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/BannerNotification.ts" type=".ts" size="213" lines="10" chars="213" startLine="2702" endLine="2715" -->
```ts
export class BannerNotification {
    public type: string; I/ "error", "alert", "info", "success"

    public title: string | null;

    public message: string | null;

    public dismissable: boolean;
}

```
<!-- CODESCAN_FILE_END -->

---

### 30. `InsuranceApp/src/models/components/DataField.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/DataField.ts" type=".ts" size="908" lines="47" chars="908" startLine="2721" endLine="2771" -->
```ts
import type { DataFieldOption } from './DataFieldOption.js';
import type { Exposition } from './Exposition.js';
import type { PresentationRule } from './PresentationRule.js';
import type { ValueRule } from './ValueRule.js';

export class DataField {
    public fieldCode: string;

    public fieldLabel: string;
    public helpText: string;
    public helpText: string;

    public placeholder: string;

    public presentationOrder: number;

    public hidden: boolean;

    public usage: string;

    public disabled: boolean;

    public required: boolean;

    public fieldType: string;

    public regex?: string;

    public maxLength: number;

    public default: string;

    public value: string;

    public options: DataFieldOption[];

    public exposition: Exposition[];

    public presentationRules: PresentationRule[];

    public label?: string;

    public valueRules?: ValueRule[];

    public questionId?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 31. `InsuranceApp/src/models/components/DataFieldOption.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/DataFieldOption.ts" type=".ts" size="185" lines="12" chars="185" startLine="2777" endLine="2792" -->
```ts
export class DataFieldOption {
    public order: number;

    public label: string;

    public hidden: boolean;

    public disabled: boolean;

    public value?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 32. `InsuranceApp/src/models/components/DestinationItem.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/DestinationItem.ts" type=".ts" size="165" lines="8" chars="165" startLine="2798" endLine="2809" -->
```ts
import type { DestinationRule } from './DestinationRule.js';

export class DestinationItem {
    public destination: string;

    public rules: DestinationRule[];
}

```
<!-- CODESCAN_FILE_END -->

---

### 33. `InsuranceApp/src/models/components/DestinationRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/DestinationRule.ts" type=".ts" size="124" lines="8" chars="124" startLine="2815" endLine="2826" -->
```ts
export class DestinationRule {
    public field: string;

    public value: string;

    public evaluate?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 34. `InsuranceApp/src/models/components/DisplayRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/DisplayRule.ts" type=".ts" size="87" lines="6" chars="87" startLine="2832" endLine="2841" -->
```ts
export class DisplayRule {
    public field: string;
    public value: string;
    public value: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 35. `InsuranceApp/src/models/components/Exposition.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/Exposition.ts" type=".ts" size="195" lines="10" chars="195" startLine="2847" endLine="2860" -->
```ts
import type { SubstitutionItem } from './SubstitutionItem.js';

export class Exposition {
    public order: number;

    public content: string;

    public substitutions?: SubstitutionItem[];
}

```
<!-- CODESCAN_FILE_END -->

---

### 36. `InsuranceApp/src/models/components/ExternalApplication.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ExternalApplication.ts" type=".ts" size="3496" lines="76" chars="3496" startLine="2866" endLine="2945" -->
```ts
import type { BannerNotification } from './BannerNotification.js';
import { ModalInformation } from './ModalInformation.js';

export class ExternalApplication {
    // application metadata fields, provided for general processing decisions and display in headers/footers/etc as needed
    public appId: string;

    public appStatus: string = null; I/ "InProgress", "Pending", "Approved", "Closed",
"Declined"
    public appSubStatus: string = null; I/ "InProgress", "Pending", "ApplicantNotInsured", "Approved", "Submitted","priorApplication","AppInfoDecline"

    public underwritingStatus: string = null; I/ "Incomplete", "Pending", "Approved", "Declined"

    public billingStatus: string = null; I/ "Incomplete", "Verified"

    public insuredStatus: string = null; I/ "Incomplete", "Approved"

    public isFirstMonthPaymentOneDollar: boolean = false;

    public coverageAmount: string = null;

    public premiumAmount: string = '??.??';

    "Annublic paymentFrequency: string = Monthly'; }"Monthly","Quarterly","semiannual"

    public insuredFirstName: string = null;

    public insuredFullName: string = null;

    Il URLs, from core product spec, unless override values were provided when starting the application
    public urlSuccessRedirect: string = null; Il URL to redirect user's browser to when the application is successful.

    appiabtioncinedrect string nullURL to redirect the user's browser toif the

    public urlStartOver: string = null; // URL to redirect user's browser to in order to start over creating a new application.

    public urlSource: string = null; Il URL to redirect the user's browser back to if they hit the "back" button on the first page of the application.

    public urlPrescriptionDecline: string = null; I/ URL to redirect the user's browser to if they do not give permission to check prescriptions, or to cancel the application.

    Il phone numbers, from core product spec, unless override values were provided when starting the application
    public phoneHeader: string = null; // Phone Number displayed in the web page header of all pages except Confirmation and Decline pages.

    public phoneContact: string = null; Il Phone Number provided to the consumer to contact forpartial coverage scenarios, or maxed out coverage.

    public phoneconfirm: string = null; I/ Phone Number displayed in header on Confirmation webpage.

    public phoneDecline: string = null; /l Phone Number provided to the consumer to contact TruStage on Instant Decline, or Rx Decline page headers.

    Il partner info fields, only set if a Partner or CU contract number was specified when starting the application
    public partnerContractNumber?: string;

    public partnerLogoUrl?: string; 11 https://trustageimagesdo1.azureedge.net/logo/[ContractNumber].png may return no data if we do not have logo for partner

    public partnerMarketingName?: string; 1/ or Operational or Legal name, if marketing or

    public partnerLegalName?: string;

    public partnerWebSite?: string; // for use if logo/name should link out to site

    public partnerPhone?: string;

    public partnerAddrLine1?: string;

    public partnerAddrCity?: string:

    public partnerAddrState?: string;

    public partnerAddrZip?: string;

    // banners for the FE to display for the current segment
    public banners?: BannerNotification[];

    public modals?: ModalInformation[];
}

```
<!-- CODESCAN_FILE_END -->

---

### 37. `InsuranceApp/src/models/components/FieldGroup.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/FieldGroup.ts" type=".ts" size="652" lines="33" chars="652" startLine="2951" endLine="2987" -->
```ts
import type { DataField } from './DataField.js';
import type { Exposition } from './Exposition.js';

export class FieldGroup {
    public groupCode: string;

    public groupTitle: string;

    public groupSubTitle: string;

    public groupType: string; // "basic", "progress", "core", "receipt", "terms-summary"

    public arialabel: string;

    public helpText: string;

    public isComplete: boolean;

    public presentationOrder: number;

    public hidden: boolean;

    public disabled: boolean;

    public required: boolean;

    public dataFields: DataField[];

    public exposition: Exposition[];

    public jsonValueField?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 38. `InsuranceApp/src/models/components/GroupType.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/GroupType.ts" type=".ts" size="194" lines="9" chars="194" startLine="2993" endLine="3005" -->
```ts
export enum GroupType {
    BASIC = 'basic',
    CORE = 'core',
    PROGRESS = 'progress',
    RECEIPT = 'receipt'.
    REPEATABLE = 'repeatable',
    TERMS_SUMMARY = 'terms-summary',
}

```
<!-- CODESCAN_FILE_END -->

---

### 39. `InsuranceApp/src/models/components/InsuranceAppDataValue.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/InsuranceAppDataValue.ts" type=".ts" size="284" lines="14" chars="284" startLine="3011" endLine="3028" -->
```ts
// Individual Data Value for a insurance application
//

export class InsuranceAppDataValue {
    public fieldCode: string;

    public value: string = *";

    constructor(code: string, value: string) {
        this.fieldCode = code;
        this.value = value;
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 40. `InsuranceApp/src/models/components/InsuranceFormInfo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/InsuranceFormInfo.ts" type=".ts" size="302" lines="14" chars="302" startLine="3034" endLine="3051" -->
```ts
//
// Subset of Insurance Form data, used to include Insurance Form information within Insurance Application information.
//

export class InsuranceFormInfo {
    public formId: string;

    public formName: string;

    public formVersion: string;

    public formTemplateType: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 41. `InsuranceApp/src/models/components/ModalInformation.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ModalInformation.ts" type=".ts" size="256" lines="8" chars="256" startLine="3057" endLine="3068" -->
```ts
export class ModalInformation {
    public id: string; I// descriptive name corresponding to a modal in DIxUI

    public title: string | null; I/ title of the modal, will appear as header

    public body: string | null; I/ body text of the modal
}

```
<!-- CODESCAN_FILE_END -->

---

### 42. `InsuranceApp/src/models/components/PresentationRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/PresentationRule.ts" type=".ts" size="188" lines="12" chars="188" startLine="3074" endLine="3089" -->
```ts
export class PresentationRule {
    public field: string;

    public value: string;

    public hidden: boolean;

    public required: boolean;

    public operator: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 43. `InsuranceApp/src/models/components/ProductInfo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ProductInfo.ts" type=".ts" size="452" lines="22" chars="452" startLine="3095" endLine="3120" -->
```ts
//
Il Subset of Core Product data, used to include product information within the Insurance Application information.
//

export class ProductInfo {
    public productId: string;

    public name: string = null;

    public version: number = null;

    public category: string = null;

    public type: string = null;

    public subtype: string = null;

    public tenantId: string;

    public productTemplateId: string = null;
}

```
<!-- CODESCAN_FILE_END -->

---

### 44. `InsuranceApp/src/models/components/Progress.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/Progress.ts" type=".ts" size="752" lines="34" chars="752" startLine="3126" endLine="3163" -->
```ts
import type { ProgressItem } from './ProgressItem.is';

export class Progress {
    public sectionsCount: number = O;

    public sectionsComplete: number = O;

    public sectionsRequired: number = O;

    public segmentsCount: number = O;

    public segmentsComplete: number = O;

    public segmentsRequired: number = O;

    public currentSection: number = O;

    public currentSegment: number = O;

    public currentSegmentCode: string = null;

    public currentProgItemCode: string = null;

    public readOnlyCurrentSection: number;

    public readOnlyCurrentSegment: number;

    public readOnlyCurrentSegmentCode: string = null;

    public readOnlyCurrentProgItemCode: string = null;

    public progressItemList: ProgressItem[] = [];
}

```
<!-- CODESCAN_FILE_END -->

---

### 45. `InsuranceApp/src/models/components/ProgressItem.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ProgressItem.ts" type=".ts" size="979" lines="33" chars="979" startLine="3169" endLine="3205" -->
```ts
import type { DisplavRule } from './DisplavRule.is';
import type { ProgressItemSegment } from './ProgressItemSegment.js';

export class ProgressItem {
    public progressItemTitle: string;

    public arialabel: string;

    public progressItemCode: string;

    public isComplete: boolean = false;

    public active: boolean = false;

    public display: boolean = false;

    public startTimestamp: string = null;

    public completeTimestamp: string = null;

    public progressSegmentCount: number = 0;

    public progressSegmentsComplete: number = 0;

    public displayRules?: DisplayRule[] = []; I/ we don't show these to CDX/LOX

    public sectionNumber?: number = null; I/ we don't show this to CDX/LOX (confusing because missing numbers when optional segments are hidden)

    public segmentNumber?: number = null; I/ first segment in the section that is included in the traversal sequence (changes with updates)

    public segments: ProgressItemSegment[] = [];
}

```
<!-- CODESCAN_FILE_END -->

---

### 46. `InsuranceApp/src/models/components/ProgressItemSegment.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ProgressItemSegment.ts" type=".ts" size="287" lines="14" chars="287" startLine="3211" endLine="3228" -->
```ts
export class ProgressItemSegment {
    public segmentNumber: number;

    public navigationTitle: string;

    public isComplete: boolean;

    public active: boolean;

    public constructor(init?: Partial<ProgressItemSegment>) {
        Object.assign(this, init);
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 47. `InsuranceApp/src/models/components/ProgressTo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ProgressTo.ts" type=".ts" size="186" lines="12" chars="186" startLine="3234" endLine="3249" -->
```ts
export class ProgressTo {
    public destination: string;

    public rules: Rule[];
}

export interface Rule {
    field: string;
    value: string;
    evaluate?: string;
}

```
<!-- CODESCAN_FILE_END -->

---
## 48. 'InsuranceApp/src/models/components/SubstitutionItem.ts'
### 48. `InsuranceApp/src/models/components/SubstitutionItem.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/SubstitutionItem.ts" type=".ts" size="170" lines="8" chars="170" startLine="3255" endLine="3266" -->
```ts
import type { SubstitutionRule } from './SubstitutionRule.js';

export class SubstitutionItem {
    public substitution: string;

    public rules: SubstitutionRule[];
}

```
<!-- CODESCAN_FILE_END -->

---

### 49. `InsuranceApp/src/models/components/SubstitutionRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/SubstitutionRule.ts" type=".ts" size="125" lines="8" chars="125" startLine="3272" endLine="3283" -->
   e=".ts" size="125" lines="8" chars="125" startLine="3272" endLine="3283" -->
   >>
    public field: string:

    public value: string:

    public evaluate?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 50. `InsuranceApp/src/models/components/TenantInfo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/TenantInfo.ts" type=".ts" size="282" lines="14" chars="282" startLine="3289" endLine="3306" -->
```ts
//
Il Subset of Tenant data, used to include tenant information within Insurance Application Data
event.                                                                         ` `

export class TenantInfo {
    public tenantId: string;

    public contractNumber: string;

    public legalName: string;

    public defaultZipCode: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 51. `InsuranceApp/src/models/components/ValueRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ValueRule.ts" type=".ts" size="243" lines="14" chars="243" startLine="3312" endLine="3329" -->
   e="243" lines="14" chars="243" startLine="3312" endLine="3329" -->
   ts
    public use?: string;

    public fieldCodes?: stringll;

    public jsonAttribute?: string:

    public expression?: string;

    public jsonAttributeArray?: stringl];

    public values?: stringl];
}

```
<!-- CODESCAN_FILE_END -->

---

### 52. `InsuranceApp/src/models/components/ValueRuleUses.ts`
<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ValueRuleUses.ts" type=".ts" -->
<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/components/ValueRuleUses.ts" type=".ts" size="140" lines="5" chars="140" startLine="3335" endLine="3343" -->
```ts
export enum ValueRuleUses {
    USE_FIELD_GROUP_JSON = 'USE_FIELD_GROUP_JSON',
    USE_FIELD_GROUP_CONCAT = 'USE_FIELD_GROUP_CONCAT',
}

```
<!-- CODESCAN_FILE_END -->

---

### 53. `InsuranceApp/src/models/eventHub/EventTypes.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/eventHub/EventTypes.ts" type=".ts" size="617" lines="11" chars="617" startLine="3349" endLine="3363" -->
```ts
// Insurance App Events
const EVENT_TYPE_INSURANCE_APP_CREATED = 'InsuranceApp.Created'; I/ application created in the
database
const EVENT TYPE INSURANCE APP STARTED = 'InsuranceApp.Started'; I/ application started by an

export {
    EVENT_TYPE_INSURANCE_APP_CREATED,
    EVENT_TYPE_INSURANCE_APP_STARTED, // published only when application started via POST /v1/public/start-insurance-application
    EVENT_TYPE_INSURANCE_APP_SUBMITTED,
};

```
<!-- CODESCAN_FILE_END -->

---

### 54. `InsuranceApp/src/models/payment/ChaseProcessedPaymentResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/payment/ChaseProcessedPaymentResponse.ts" type=".ts" size="1830" lines="68" chars="1830" startLine="3369" endLine="3440" -->
   es="68" chars="1830" startLine="3369" endLine="3440" -->
   ts
    procStatus: string:
    procStatusMessage: string;
    profileProcStatus: string;
    profileProcStatusMsg: string;
    approvalStatus: string;
    respCode: string:
    respCodeMessage: string:
    avsRespCode: string;
    cvvRespCode: string;
    authorizationCode: string;
    txRefNum: string;
    txRefIdx: string;
    respDateTime: string:
    hostRespCode: string:
    hostAVSRespCode: string:
    retryAttempCount: string;
    pymtBrandResponseCodeCategory: string;
    pymtBrandAuthResponseCode: string;
    customerRefNum: string;
    mitReceivedTransactionID: string;
    retryTrace: string;
    visaVbVRespCode: string;
    cardBrand: string;
}

export interface ChaseProviderResponse {
    txn_guid: string;
    token_id: string;
    tds_auth_status: string;
    gateway: ChaseProviderResponseGateway;
    status: string;
    status_code: string;
    status_message: string;
    gateway_code: string:
    gateway_message: string:
    uid: string:
    order_id: string;
    card_brand: string:
    billing_name: string:
    postal_code: string;
    mpan: string;
    exp_month: string;
    exp_year: string;
    total_amount: string:
}

export interface ChaseProcessedPaymentResponse {
    paymentUid: string:
    transactionGuid: string;
    paymentToken: string:
    totalAmount: string;
    cardExpirationMonth: string:
    cardExpirationYear: string;
    nameOnCard: string:
    postalCode: string:
    customerReferenceNumber: string:
    maskedCardNumber: string;
    cardBrand: string;
    orderId: string;
    authStatus: string:
    paymentStatus: string;
    paymentStatusCode: string;
    paymentStatusMessage: string;
    provider: string;
    providerResponse: ChaseProviderResponse;
}

```
<!-- CODESCAN_FILE_END -->

---

### 55. `InsuranceApp/src/models/payment/PaymentCollectionUrlRequest.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/payment/PaymentCollectionUrlRequest.ts" type=".ts" size="503" lines="28" chars="503" startLine="3446" endLine="3477" -->
```ts
export interface PaymentCollectionUrlRequest {
    customerId?: string;
    paymentMethod?: string;
    representative?: Representative;
    prefilledPaymentInfo?: PaymentInfo;
}

interface Representative {
    email?: string;
}

interface PaymentInfo {
    address?: Address;
    contact?: Contact;
    name?: string;
}

interface Address {
    streetAddress?: string;
    city?: string;
    state?: string;
    zipCode?: string;
}

interface Contact {
    email?: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 56. `InsuranceApp/src/models/voice/GetCurrentVoiceEventStatusResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/GetCurrentVoiceEventStatusResponse.ts" type=".ts" size="701" lines="27" chars="701" startLine="3483" endLine="3513" -->
```ts
import type { VoiceSessionEventType } from './UpdateVoiceSessionCallbackRequest.js';

interface GetCurrentVoiceEventStatus {
    id: number;
    phoneNumber: string;
    accessCode: string;
    eventStatus: VoiceSessionEventType;
}

interface SuccessGetCurrentVoiceEventStatusResponse {
    success: true;
    status: GetCurrentVoiceEventStatus;
}

interface FailedGetCurrentVoiceEventStatusResponse {
    success: false;
    errorBody: {
        httpStatusCode: number;
        error: string;
    };
}

export type GetCurrentVoiceEventStatusReponse =
    SuccessGetCurrentVoiceEventStatusResponse I FailedGetCurrentVoiceEventStatusResponse;

export type { FailedGetCurrentVoiceEventStatusResponse };

```
<!-- CODESCAN_FILE_END -->

---

### 57. `InsuranceApp/src/models/voice/GetVoiceSessionResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/GetVoiceSessionResponse.ts" type=".ts" size="448" lines="18" chars="448" startLine="3519" endLine="3540" -->
```ts
interface GetVoiceSessionResponse {
    id: number;
    status: string;
    substatus: string;
    phoneNumber: string | undefined;
    accessCode: string | undefined;
    expirationUTCTimestamp: string;
    metadata: Record<string, string>[] I undefined;
    callback: VoiceSessionCallback I undefined;
    requestingSystem: string;
}

interface VoiceSessionCallback {
    url: string;
}

export type { GetVoiceSessionResponse };

```
<!-- CODESCAN_FILE_END -->

---

### 58. `InsuranceApp/src/models/voice/GetVoiceVendorStatusResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/GetVoiceVendorStatusResponse.ts" type=".ts" size="610" lines="27" chars="610" startLine="3546" endLine="3576" -->
```ts
interface GetVoiceVendorStatusResponse {
    name: string;
    description?: string;
    status: string;
    components: SubComponent[];
}

interface SubComponent {
    name: string;
    description?: string;
    status: string;
}

interface HealthyVoiceVendorStatusResponse {
    healthy: true;
    body: GetVoiceVendorStatusResponse;
}

interface UnhealthyVoiceVendorStatusResponse {
    healthy: false;
    body: unknown;
}

export type VoiceVendorStatusReturn = HealthyVoiceVendorStatusResponse I UnhealthyVoiceVendorStatusResponse;

export type { GetVoiceVendorStatusResponse };

```
<!-- CODESCAN_FILE_END -->

---

### 59. `InsuranceApp/src/models/voice/StartVoiceSessionRequest.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/StartVoiceSessionRequest.ts" type=".ts" size="378" lines="17" chars="378" startLine="3582" endLine="3602" -->
```ts
import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface StartVoiceSessionRequest {
    requestingSystem: string;
    expires: string;
    metadata: VoiceSessionMetadata;
    callback: VoiceSessionCallback;
    autoArchive: boolean;
}

interface VoiceSessionCallback {
    url: string;
    events: string[];
}

export type { StartVoiceSessionRequest };

```
<!-- CODESCAN_FILE_END -->

---

### 60. `InsuranceApp/src/models/voice/StartVoiceSessionResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/StartVoiceSessionResponse.ts" type=".ts" size="177" lines="9" chars="177" startLine="3608" endLine="3620" -->
```ts
interface StartVoiceSessionResponse {
    id: number;
    status: string;
    phoneNumber: string;
    accessCode: string;
}

export type { StartVoiceSessionResponse };

```
<!-- CODESCAN_FILE_END -->

---
## 61. 'InsuranceApp/src/models/voice/UpdateVoiceSessioncallbackRequest.ts'
### 61. `InsuranceApp/src/models/voice/UpdateVoiceSessionCallbackRequest.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/UpdateVoiceSessionCallbackRequest.ts" type=".ts" size="1136" lines="34" chars="1136" startLine="3626" endLine="3663" -->
```ts
import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface UpdateVoiceSessionCallbackRequestData {
    providerCallId: string;
    signatureSessionId: number;
    metadata: VoiceSessionMetadata;
}

interface UpdateVoiceSessionCallbackRequest {
    specVersion: string;
    type: VoiceSessionEventType;
    source: string;
    subject: string;
    id: string;
    time: string;
    dataContentType: string;
    dataSchema: string;
    data: UpdateVoiceSessionCallbackRequestData;
}

export enum VoiceSessionEventType {
    SignedDocumentFilesAvailable = 'SignedDocumentFilesAvailable',
    VoiceRecordingFileAvailable = 'VoiceRecordingFileAvailable',
    DocumentSignaturesComplete = 'DocumentSignaturesComplete',
    SignatureSessionCanceled = 'SignatureSessionCanceled',
    VoiceRecordingStarted = 'VoiceRecordingStarted',
    VoiceRecordingcComplete = 'VoiceRecordingcomplete',
    SignatureSessionArchived = 'SignatureSessionArchived',
    VoiceRecordingCanceled = 'VoiceRecordingCanceled',
    SignatureSessionInvalidated = 'SignatureSessionInvalidated'.
}

export type f UpdateVoiceSessionCallbackRequest J;

```
<!-- CODESCAN_FILE_END -->

---

### 62. `InsuranceApp/src/models/voice/UpdateVoiceSessionCallbackResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/UpdateVoiceSessionCallbackResponse.ts" type=".ts" size="473" lines="19" chars="473" startLine="3669" endLine="3691" -->
```ts
import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface SuccessUpdateVoiceSessionData {
    success: true;
    metadata: VoiceSessionMetadata;
}

interface FailedUpdateVoiceSessionData {
    success: false;
    errorBody: {
        httpStatusCode: number;
        error: string;
    };
}

export type UpdateVoiceSessionCallbackResponse = SuccessUpdateVOiceSessionData I FailedUpdateVoiceSessionData;

export type { FailedUpdateVoiceSessionData };

```
<!-- CODESCAN_FILE_END -->

---

### 63. `InsuranceApp/src/models/voice/VoiceSessionMetadata.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/voice/VoiceSessionMetadata.ts" type=".ts" size="237" lines="11" chars="237" startLine="3697" endLine="3711" -->
```ts
interface VoiceSessionMetadata {
    policyNumber: string;
    applicationId: string;
    productCode: string;
    issueState: string;
    tenantId?: string;
    correlationId?: string;
}

export type { VoiceSessionMetadata };

```
<!-- CODESCAN_FILE_END -->

---

### 64. `InsuranceApp/src/models/Actions.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/Actions.ts" type=".ts" size="167" lines="5" chars="167" startLine="3717" endLine="3725" -->
```ts
export const ACTION_FORWARD = 'Forward';
export const ACTION_BACK = 'Back';
export const ACTION_SEEK_TO_END = 'SeekToEnd';
export const ACTION_JUMP_TO = 'JumpTo';

```
<!-- CODESCAN_FILE_END -->

---

### 65. `InsuranceApp/src/models/AgentLicense.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/AgentLicense.ts" type=".ts" size="203" lines="12" chars="203" startLine="3731" endLine="3746" -->
```ts
export class AgentLicense {
    public agentId: string;

    public orgContractNumber: string;

    public state: string;

    public productCode: string;

    public validLicense: boolean;
}

```
<!-- CODESCAN_FILE_END -->

---

### 66. `InsuranceApp/src/models/AppExperience.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/AppExperience.ts" type=".ts" size="93" lines="5" chars="93" startLine="3752" endLine="3760" -->
```ts
export enum AppExperience {
    DIRECT_TO_CONSUMER = 'DTC',
    AGENT_ASSISTED = 'AA',
}

```
<!-- CODESCAN_FILE_END -->

---

### 67. `InsuranceApp/src/models/AppLanguageRecord.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/AppLanguageRecord.ts" type=".ts" size="1819" lines="32" chars="1819" startLine="3766" endLine="3801" -->
   e="1819" lines="32" chars="1819" startLine="3766" endline="3801" -->
   ts
//
I/ record to maintain different application text displayed to the user within an application,
Il based on what the use of the language is for, and the Product & State for the specific application.
Il Typically, for each Usage and Product Code, there would be a default record used for all states unless an override record exits.
I/ The default record simply contain "*" for the statesList attribute.
Il If a few states use language/text different from the default, then a record for the languageused by those states would be created and
Il the statesList attribute would contain a comma separated list of the uppercase state abbreviations to use that language for (e.g "CA,CT,DC,DE,ND,SD,VT").
//
export class AppLanguageRecord {
    public appusageCode: string;: II Usage of the application language

    public productCode: string; I/ Life Systems product code the application language is for

    public statesList: string; // List of comma separated State Abbreviations this language is for, or "*" if default used for all states unless a specific override is provided

    public appLanguage: string; // Application Language (this text may include markdown & html)

    constructor(appUsageCode: string, productCode: string, statesList: string, appLanguage: string) {
        this.appUsageCode = appUsageCode;
        this.productCode = productCode;
        this.statesList = statesList;
        this.appLanguage = appLanguage;
    }
}

export enum AppUsageCodes {
    USAGE_RX_AUTH = 'RX-AUTHORIZATION', // State specific Prescription (Rx) Authorization text for a product
    USAGE_AGENT_RX_AUTH = 'AGENT-RX-AUTHORIZATION',
    USAGE_TC_FRAUD = 'T&C-FRAUD-STATEMENT', // State specific Fraud text for Terms & Conditionssegment of a product
}

```
<!-- CODESCAN_FILE_END -->

---

### 68. `InsuranceApp/src/models/AppNavigationResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/AppNavigationResponse.ts" type=".ts" size="1829" lines="48" chars="1829" startLine="3807" endLine="3858" -->
```ts
//
// Insurance Application response record
//

import type { InsuranceFormInfo } from './components/InsuranceFormInfo.js';
import type { ProductInfo } from './components/ProductInfo.js';
import type { Progress } from './components/Progress.js';
import type { InsuranceSegmentJsonObj } from './InsuranceSegmentJsonObj.js';
import type { ExternalApplication } from './components/ExternalApplication.js';

export class AppNavigationResponse {
    public insuranceAppId: string: // [READ-ONLY] DLX internal reference ID for Insurance Application

    public consumerId: string = null;

    public memberNumber: string = null;

    public coreProduct: ProductInfo; II [READ-ONLY]

    public insuranceForm: InsuranceFormInfo; // [READ-ONLY]

    public recordstate: string; I/ [READ-ONLY] Record state for the Insurance Application. "In Progress", "Abandoned", "Pending Decision", etc

    public insuranceAppVersion: number = 1; // [READ-ONLY] Version of Insurance Application JSON

    public complete: boolean = false; I/ [READ-ONLY] Indicator if all segments of application are complete

    public submittedDate: string = null; I/ [READ-ONLY] Timestamp of when the Application was Submitted, if ever

    public createdDate: string; I/ [READ-ONLY] Timestamp of when the Application was first

    public progress: Progress; // [READ-ONLY] insurance progress JSON object

    public encryptedLastFourSSN: string; I/ encrypted last four of SSN from InsuranceAppEncryptedLastFour

    public lastUpdated: string; I/ [READ-ONLY] Timestamp of when the Application was last updated

    public forwardEnabled: boolean;

    public backEnabled: boolean;

    public segment: InsuranceSegmentJsonObj; I/ collection of insurance segment JSON objects

    public externalApp: ExternalApplication;

    public sessionId: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 69. `InsuranceApp/src/models/AppResult.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/AppResult.ts" type=".ts" size="6135" lines="165" chars="6135" startLine="3864" endLine="4032" -->
```ts
/* eslint-disable max-classes-per-file */
export interface InputFieldError {
    code: number;
    reason?: string; // optional text reason/meaning of code
    fieldCode?: string;
    fieldMessage?: string;
}

export class AppResult {
    public code: number; I/ remove after frontend updates

    public reason?: string; // optional text reason/meaning of code //remove?

    public redirect: boolean;

    public redirectUrl?: string:

    public bannerType?: string;

    public bannerDismissible?: boolean;

    public bannerTitle?: string:

    public bannerMessage?: string:

    public fieldCode?: string; // remove after frontend updates

    public fieldMessage?: string; I/ remove after frontend updates

    public failedAttempts?: string; I// optional, only used when code = RC_BAD_ACH

    public inputFieldErrors?: InputFieldError[];

    constructor(code: number, reason?: string) {
        this.code = code;
        if (typeof reason !== 'undefined') {
            this.reason = reason;
        }
        this.redirect = false;
        this.inputFieldErrors = [];
    }

    public setBanner(
        type: string.
        dismissible: boolean,
        title: string,
        message: string.
        fieldCode?: string,
        fieldMessage?: string
    ) {
        this.bannerType = type;
        this.bannerDismissible = dismissible;
        this.bannerTitle = title;
        this.bannerMessage = message;
        if (fieldcode) {
            this.fieldCode = fieldCode;
        }
        if (fieldMessage) {
            this.fieldMessage = fieldMessage:
        }
    }

    public addInputFieldError(error: InputFieldError) {
        this.inputFieldErrors = [...this.inputFieldErrors, error];
    }
}

class BannerType {
    public readonly ERROR = 'Error';

    public readonly WARN = 'Warn';

    public readonly INFO = 'Info';
}
export const bannerType = new BannerType();

class AppResultCode {
    public readonly RC_SYSTEM_FAIL = -200;

    public readonly RC_SYSTEM_UNAVAILABLE = -1;

    public readonly RC_SUCCESS = 0;

    public readonly RC_PENDING = 10;

    public readonly RC_DECLINED = 100;

    public readonly RC_PRIOR_DECLINED = 110;

    public readonly RC_POTENTIAL_BAD_ACTOR = 120; I/ Used for most bad actor checks

    public readonly RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION = 125; I/ used for the id verification step, which is the bad actor check but specifically Ideology (04/17/2026)

    public readonly RC_NOT_THE_INSURED = 130;

    public readonly RC_NO_RX_PERMISSION = 135;

    public readonly RC_NO_CONSENT = 136;

    public readonly RC_USER_CANCELED = 137;

    public readonly RC_USER_VOIDED = 138;

    public readonly RC_COVERAGE_MAX = 140;

    public readonly RC_UNDESIRED_COVERAGE = 145;

    public readonly RC_MAX_BILL_VERIFY = 150;

    public readonly RC_NO_REPLACEMENT_IN_STATE = 160; // we currently cannot process "replacement" policies online for this product for the applicant's specified state of residence

    public readonly RC_STOLI_KNOCKOUT = 170;

    public readonly RC_RX_CHECK_FAIL = 200;

    public readonly RC_BAD_DATA = 500; // CAS returned an HTTP 400 Bad Data response with a message we do not typically look for or expect

    public readonly RC_CONFLICT = 501; // CAS returned an HTTP 409 Conflict response

    public readonly RC_GATEWAY_TIMEOUT = 502; // Received an HTTP 504 Gateway Timeout response from CAS (Life Systems may be down or unavailable)

    public readonly RC_ZIP_MISMATCH = 510; // The Zip Code (Postal Code) provided does not match the State the application is for

    public readonly RC_INVALID_EMAIL = 515; // The provided email address does not pass the rules required for CAS to consider the email a valid address

    public readonly RC_BAD_CARRIER = 520; 1/ The Carrier name provided is not a known carrier and cannot be used

    public readonly RC_BAD_ACTOR_FAIL_1 = 530; I/ The provided applicant information failed a "bad actor" check and must be changed to continue (a second failure with close the application)

    public readonly RC_INVALID_SSN = 540; 1/ The SSN provided does not pass the rules required to be considered a valid SSN

    public readonly RC_INVALID_ADDR_FIRST_LINE = 541; I/ first line of address requires at least 1 digit and 1 alpha character

    public readonly RC_INVALID_ADDR_CHARACTERS = 542; I/ only characters allowed in address are: alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens

    public readonly RC_INVALID_PHONE_NUMBER = 543; // all digits in phone number cannot be the same

    public readonly RC_CAPTCHA_FAIL = 550; // The reCAPTCHA token provided did not pass validation and the user must try again

    public readonly RC_INVALID_ESTATE_COUNT = 560; // There can only be one estate beneficiary provided.

    public readonly RC_VOICE_SIGNATURE_UNAVAILABLE = 570; I/ We could not reach out to the voice signature API itself.

    public readonly RC_VOICE_VENDOR_UNAVAILABLE = 580; 1/ The voice vendor (twilio) is unavailable.

    public readonly RC_VOICE_RECORDING_NOT_FOUND = 590; // The voice recording id is not found or cannot be retrieved from the voice recording system.

    public readonly RC_VOICE_RECORDING_INCOMPLETE = 591; I/ A new voice session was started but

    public readonly RC_BAD_ROUTING_NUM = 600; II The provided routing number does not appear tobe assigned to a known financial institution

    public readonly RC_BAD_ACH = 601; I/ The provided account number did not pass account verification and cannot be used

    public readonly RC_INVALID_ACCOUNT_NO = 602; I1I The provided account number must be between4-17 digits and cannot be all 0's

    public readonly RC_PAY_DATE_NEW_PREMIUM = 701;

    public readonly RC_PAY_DATE_NOT_ELIGIBLE = 702;

    public readonly RC_PAY_DATE_MAX_COVERAGE = 703;

    public readonly RC_ADBO_KNOCKOUT = 175;
}
export const appResultCode = new AppResultCode();

```
<!-- CODESCAN_FILE_END -->

---

### 70. `InsuranceApp/src/models/CaptchaAction.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/CaptchaAction.ts" type=".ts" size="156" lines="8" chars="156" startLine="4038" endLine="4049" -->
```ts
export enum CaptchaAction {
    READ = 'read',
    NAVIGATE = 'navigate'.
    PAYMENT = 'payment',
    SUBMIT = 'submit',
    SUMMARY = 'summary'.
}

```
<!-- CODESCAN_FILE_END -->

---

### 71. `InsuranceApp/src/models/CasUpdateResult.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/CasUpdateResult.ts" type=".ts" size="465" lines="15" chars="465" startLine="4055" endLine="4073" -->
```ts
import type { ApiError } from 'cmfg-dlx-common';
import type { AppResult } from './AppResult.js';

Il container to hold results of call to update CASv2 with application values
//
export class CasUpdateResult {
    public appResultCode: number;

    public updateQuote: boolean;

    public appResult?: AppResult; // optional, included if appResultCode != RC_sucCESS

    public apiError?: ApiError; // optional, included if response from IPA included an ApiError
}

```
<!-- CODESCAN_FILE_END -->

---

### 72. `InsuranceApp/src/models/DataFieldInventory.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/DataFieldInventory.ts" type=".ts" size="24520" lines="539" chars="24520" startLine="4079" endLine="4621" -->
```ts
class DataFieldInventory {
    public readonly FormCategory = 'FIELD-FORM-CATEGORY';

    public readonly ApplicationExperience = 'FIELD-APPLICATION-EXPERIENCE';

    public readonly RefererContractNumber = 'FIELD-CONTRACT-NUMBER';

    public readonly CoreProductMediaUrl = 'FIELD-PRODUCT-MEDIA-URL';

    public readonly FinalRatesSectionNumber = 'FIELD-FINAL-RATES-SECTION_NUMBER';

    public readonly FinalRatesSegmentNumber = 'FIELD-FINAL-RATES-SEGMENT-NUMBER';

    public readonly FinalRatesSubmit = 'FIELD-SUBMIT-FINAL-RATE';

    public readonly AudioRecordingAuth = 'FIELD-AUDIO-RECORD-AUTH';

    public readonly Gender = 'FIELD-GENDER';

    public readonly TobaccoUse = 'FIELD-TOBACCO-USE';

    public readonly LifeInsuranceServiceProvider = 'FIELD-INSURANCE-SERVICE-PROVIDER';

    public readonly LifeInsuranceProductCode = 'FIELD-INSURANCE-PRODUCT-CODE'; I/ CAS Product ode

    public readonly LifeInsuranceProductName = 'FIELD-INSURANCE-PRODUCT-NAME'; I/ Core Product Name

    public readonly LifeInsuranceProductType = 'FIELD-INSURANCE-PRODUCT-TYPE';

    public readonly LifeInsurancePremiumAmount = 'FIELD-INSURANCE-PREMIUM-AMOUNT';

    public readonly LifeInsurancePremiumFrequency = 'FIELD-INSURANCE-PREMIUM-FREQUENCY';

    public readonly CreateDocuments = 'FIELD-CREATE-DOCUMENTS';

    public readonly ReviewInsuranceProductType = 'FIELD-INSURANCE-PRODUCT-TYPE';

    public readonly LifeInsuranceProductCoverage = 'FIELD-INSURANCE-COVERAGE'; I/ Coverage amount being applied for

    public readonly ProductMaxCoverage = 'FIELD-PRODUCT-MAX-COVERAGE'; 1/ Maximum coverage available for Product

    public readonly LifeInsuranceProductMaxCoverage = 'FIELD-INSURANCE-MAX-COVERAGE'; //Maximum coverage still available for this applicant, if known

    public readonly CoverageAdjustApproval = 'FIELD-COVERAGE-ADJUST-APPROVAL';

    public readonly AdjustedCoverage = 'FIELD-ADJUSTED-COVERAGE';

    public readonly AdjustedCoverageMonthlyPremium = 'FIELD-ADJUSTED-COVERAGE-MONTHLY-PREMIUM';

    public readonly LifeInsuranceProductMinCoverage = 'FIELD-INSURANCE-MIN-COVERAGE'; //Minimum coverage for this application

    public readonly LifeInsuranceStartRequest = 'FIELD-INSURANCE-START-REQUEST-PAYLOAD';

    public readonly CollectCitizenship = 'FIELD-COLLECT-CITIZENSHIP';

    public readonly LifeInsuranceStartQuoteOptions = 'FIELD-INSURANCE-START-QUOTE-OPTIONS';

    public readonly FirstBillingDateOptions = 'FIELD-FIRST-PAYMENT-DATE-OPTIONS'; // First Payment Date - options for ACH

    public readonly FirstBillingDateOptionsCard = 'FIELD-FIRST-PAYMENT-DATE-OPTIONS-CARD'; /I First Payment Date - options for Credit Card

    public readonly BillingFinancialInstitution = 'FIELD-PAYMENT-FINANCIAL-INSTITUTION';

    public readonly UsesRawHealthQuestions = 'FIELD-USES-RAW-HEALTH-QUESTIONS';

    public readonly HealthQuestionsLocked = 'FIELD-HEALTH-QUESTIONS-LOCKED'; // set to "true" when Underwriting Status is no longer "Incomplete"

    public readonly IdentityInfoLocked = 'FIELD-IDENTITY-INFO-LOCKED'; I/ set to "true" when Insured (Research) Status is no longer "Incomplete"

    public readonly LifeInsuranceAppId = 'FIELD-EXT-INSURANCE-APP-ID'; I/ Life App ID in CAS

    public readonly LifeInsuranceAppStatus = 'FIELD-EXT-INSURANCE-APP-STATUS'; I/ [ InProgress, Pending, Approved, Declined, Abandoned, Closed J

    public readonly LifeInsuranceAppSubStatus = 'FIELD-EXT-INSURANCE-APP-SUB-STATUS'; // [InProgress, ProductQuoteInfoFailed, Pending, Approved, RxDecline, AppInfoDecline, RxAndAppInfoDecline,
    //   HpiqDecline, HpiqAndAppInfoDecline, Abandoned, SuspectedFraud, IdVerification, CoverageMaxedOut, PriorApplication.
    //   ApplicantNotInsured, InvalidAchOrCreditCard, OutsideAgeLimits.InvalidageForCoverageLimit, InvalidOwner, Submitted J

    public readonly LifeInsuranceAppUnderwritingStatus = 'FIELD-EXT-INSURANCE-APP-UNDERWRITING-STATUS'; I/ [ Incomplete, Pending, Approved, Declined, Closed ]

    public readonly LifeInsuranceAppApprovedUnderwritingClass = 'FIELD-INSURANCE-APPROVED-UNDERWRITING-CLASS'; I/ underwriting class assigned by CAS [ Standard, Preferred ]

    public readonly LifeInsuranceAppBillingStatus = 'FIELD-EXT-INSURANCE-APP-BILLING-STATUS';

    public readonly LifeInsuranceAppInsuredStatus = 'FIELD-EXT-INSURANCE-APP-INSURED-STATUS'; II (Changed to research.status in CAS)
    Il [ Incomplete, Approved, SuspectedFraudBadActor, SuspectedFraudIdentityVerification, MaxCoverageReached, RequestedCoverageOverMax J

    public readonly FailedBillingVerificationAttempts = 'FIELD-FAILED-BILLING-VERIFY-ATTEMPTS'; Il ACH Verification Failure attempt count, reported by CAS

    public readonly ContactInfoBadActorAttempts = 'FIELD-CONTACT-INFO-BAD-ACTOR-ATTEMPTS'; 1I Number of attempts to submit contact info segment under potential bad actor conditions

    public readonly BillingAuthorization = 'FIELD-BILLING-AUTHORIZATION';

    public readonly BillingMethod = "FIELD-BILLING-METHOD'; // "ACH", "CreditCard"

    public readonly BillingFrequency = 'FIELD-BILLING-FREQUENCY'; I/ "Monthly", "Quarterly", "Semiannual","Annual"

    public readonly BillingAmount = 'FIELD-BILLING-AMOUNT'; // premium amount for primary insurance only, does not include any riders or card/manual-billing sur charges

    public readonly PaymentAmountFreq = 'FIELD-PAYMENT-AMOUNT-FREQUENCY'; // combination of amount & Frequency for primary insurance only, does not include any riders or card/manual-billing sur charges, format looks like $??.?? Monthly

    public readonly BasePremiumAmountFreq = 'FIELD-BASE-PREMIUM-AMOUNT-FREQUENCY'; // Only BasePremium amount

    public readonly EnteredBillingAccountNumber = 'FIELD-PAYMENT-ACCOUNT-NUMBER'; // field usedin form

    public readonly EncryptedBillingAccountNumber = 'FIELD-ENCRYPTED-PAYMENT-ACCOUNT-NUMBER';

    public readonly BillingAccountNumberMasked = 'FIELD-PAYMENT-ACCOUNT-NUMBER-MASKED';

    public readonly BillingAchRoutingNumber = 'FIELD-PAYMENT-ROUTING-NUMBER';

    public readonly BillingPaymentDate = 'FIELD-PAYMENT-DATE';

    public readonly BillingSource = "FIELD-PAYMENT-SOURCE'; I/ "CHECKING", "SAVINGS", "CREDIT-CARD"

    public readonly BillingCoverageStartDate = 'FIELD-DISPLAY-COVERAGE-START-DATE';

    public readonly BillingDisplayCoverageStartDate = 'FIELD-DISPLAY-COVERAGE-START-DATE';

    public readonly BillingDisplayFrequency = 'FIELD-DISPLAY-BILLING-FREQUENCY';

    public readonly BillingDisplayNextBilIDate = 'FIELD-DISPLAY-NEXT-BILLING-DATE';

    public readonly CoverageAdjustmentApproval = 'FIELD-COVERAGE-ADJUST-APPROVAL';

    public readonly TermsAuthorization = 'FIELD-ELECTRONIC-TERMS-AUTHORIZATION';

    public readonly TermsPrivacyPolicy = 'FIELD-ELECTRONIC-TERMS-PRIVACY-POLICY';

    public readonly TermsDocumentsLink = 'FIELD-ELECTRONIC-TERMS-DOCUMENTS-LINK';

    public readonly TermsDocumentsConsent = 'FIELD-ELECTRONIC-TERMS-DOCUMENTS-CONSENT';

    public readonly InsuranceType = 'FIELD-INSURANCE-TYPE';

    public readonly DateOfBirth = 'FIELD-DATE-OF-BIRTH'; // applicant's date of birth YYYY-MM-DD

    public readonly DateOfBirthFormatted = 'FIELD-DATE-OF-BIRTH-FORMATTED'; I/ applicant's dateof birth MM/DD/YYY when displaying in the application (fieldType date-dob)

    public readonly ApplicantAge = 'FIELD-AGE-OF-APPLICANT';

    public readonly QuoteDOB = 'FIELD-QUOTE-DOB'; I/ YY-MM-DD, usually the same as the DateofBirth, but not if the Payment Date selected will impact the age of the applicant at IssueDate of the policy

    public readonly UsePaymentDateNewQuote = 'FIELD-USE-PAYMENT-DATE-NEW-QUOTE'; // set to "true" if application should use Payment Date resulting in new higher premium from quote

    public readonly PolicyNumber = 'FIELD-POLICY-NUMBER';

    public readonly PolicyStatus = 'FIELD-POLICY-STATUS';

    public readonly AppDocIdList = 'FIELD-APPLICATION-DOCUMENT-ID-LIST';

    public readonly ApplicantFirstName = 'FIELD-FIRST-NAME';

    public readonly ApplicantMiddleName = 'FIELD-MIDDLE-NAME';

    public readonly ApplicantLastName = 'FIELD-LAST-NAME';

    public readonly ApplicantSuffix = 'FIELD-SUFFIX';

    public readonly ApplicantFullName = 'FIELD-FULL-NAME';

    public readonly ApplicantSSN = 'FIELD-SSN';

    public readonly ApplicantEmail = 'FIELD-EMAIL-ADDRESS';

    public readonly ApplicantMiddleInitials = 'FIELD-MIDDLE-INITIALS';

    public readonly ApplicantPhoneHome = 'FIELD-HOME-PHONE';

    public readonly ApplicantPhoneCell = 'FIELD-CELL-PHONE'; // not used

    public readonly ApplicantMailingAddressLine1 = 'FIELD-MAIL-ADDR-LINE1';

    public readonly ApplicantMailingAddressLine2 = 'FIELD-MAIL-ADDR-LINE2';

    public readonly ApplicantMailingAddressLine3 = 'FIELD-MAIL-ADDR-LINE3';

    public readonly ApplicantMailingAddressCity = 'FIELD-MAIL-ADDR-CITY';

    public readonly ApplicantMailingAddressState = 'FIELD-MAIL-ADDR-STATE';

    public readonly ApplicantMailingAddressZipCode = 'FIELD-MAIL-ADDR-ZIP-CODE';

    public readonly ApplicantCurrentAddressLine1 = 'FIELD-CURR-ADDR-LINE1';

    public readonly ApplicantCurrentAddressLine2 = 'FIELD-CURR-ADDR-LINE2';

    public readonly ApplicantCurrentAddressLine3 = 'FIELD-CURR-ADDR-LINE3';

    public readonly ApplicantCurrentAddressCity = 'FIELD-CURR-ADDR-CITY';

    public readonly ApplicantCurrentAddressState = 'FIELD-CURR-ADDR-STATE';

    public readonly ApplicantCurrentAddressZipCode = 'FIELD-CURR-ADDR-ZIP-CODE';

    public readonly ApplicantCurrentAddressCountry = 'FIELD-CURR-ADDR-COUNTRY';

    public readonly ApplicantCitizenship = 'FIELD-CITIZENSHIP';

    public readonly AutoPremiumLoanProvision = 'FIELD-AUTO-PREMIUM-LOAN-PROVISION';

    public readonly ExistingCoverageCheck = 'FIELD-EXISTING-COVERAGE-CHECK';

    public readonly ApplicantCertification = 'FIELD-APPLICANT-CERTIFICATION';

    public readonly PrescriptionPermission = 'FIELD-PRESCRIPTION-PERMISSION';

    /**
     * The marketing name for a given rider. This field *cannot* be used on it's
     * own; you must provide a -{num} suffix as well to indicate which rider
     * that is named by this field, for example:
     * - FIELD-RIDER-NAME-1
     * - FIELD-RIDER-NAME-2
     *
     * See the CAS team for possible riders and their name.
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderName = (id: number): string => `FIELD-RIDER-NAME-${id}`;

    /**
     * The product code for a given rider. This field *cannot* be used on it's
     * own; you must provide a -{num} suffix as well to indicate which rider
     * this product code applies to, for example:
     * - FIELD-RIDER-PRODUCT-CODE-1
     * - FIELD-RIDER-PRODUCT-CODE-2
     *
     * See the CAS team for possible product codes for Riders.
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderProductCode = (id: number): string => `FIELD-RIDER-PRODUCT-CODE-${id}`;

    /**
     * The coverage amount for a given rider. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * rider this coverage amount applies to, for example:
     * - FIELD-RIDER-COVERAGE-1
     * - FIELD-RIDER-COVERAGE-2
     *
     * The coverage amount is a number.
     */
    /I eslint-disable-next-line class-methods-use-this
    public readonly RiderCoverage = (id: number): string => `FIELD-RIDER-COVERAGE-${id}`;

    /**
     * The premium amount for a given rider. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * rider this premium amount applies to, for example:
     * - FIELD-RIDER-PREMIUM-1
     * - FIELD-RIDER-PREMIUM-2
     *
     * The premium amount is a dollar amount string, preceded with "S" (Ex:
     * $4.00).
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderPremium = (id: number): string => `FIELD-RIDER-PREMIUM-${id}`;

    /**
     * The field that indicates that a rider has been selected. This field
     * *cannot* be used on it's own; you must provide a -{num} suffix as well to
     * indicate which rider has or has not been selected, for example:
     * - FIELD-RIDER-SELECTED-1
     * - FIELD-RIDER-SELECTED-2
     *
     * The possible values are "true", "false", or "",
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderSelected = (id: number): string => `FIELD-RIDER-SELECTED-${id}`;

    /**
     * The field contains the premium amount and the frequency separated by a
     * space. This field *cannot* be used on it's own; you must provide a -{num}
     * suffix as well to indicate which rider payment amount frequency we are
     * talking about. For example:
     * - FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-1
     * - FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-2
     *
     * The format looks like $??.?? Monthly
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderPaymentAmountFreq = (id: number): string => `FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-${id}`;

    public readonly StartAppUr1SuccessRedirect = 'FIELD-START-APP-URL-SUCCESS-REDIRECT';

    public readonly StartAppUrlDeclineRedirect = 'FIELD-START-APP-URL-DECLINE-REDIRECT';

    public readonly StartAppUr1StartOver = 'FIELD-START-APP-URL-START-OVER';

    public readonly StartAppUr1Source = 'FIELD-START-APP-URL-SOURCE';

    public readonly StartAppUrlCancel = 'FIELD-START-APP-URL-CANCEL';

    public readonly StartAppUrlPrescriptionDecline = 'FIELD-START-APP-URL-PRESCRIPTION-DECLINE';

    public readonly StartAppPhoneHeader = 'FIELD-START-APP-PHONE-HEADER';

    public readonly StartAppPhoneContact = 'FIELD-START-APP-PHONE-CONTACT';

    public readonly StartAppPhoneConfirm = 'FIELD-START-APP-PHONE-CONFIRM';

    public readonly StartAppPhoneDecline = 'FIELD-START-APP-PHONE-DECLINE';

    public readonly StartAppWebUserId = 'FIELD-START-APP-WEB-USER-ID';

    public readonly StartAppWebSessionId = 'FIELD-START-APP-WEB-SESSION-ID';

    public readonly StartAppWebABTesting = 'FIELD-START-APP-WEB-A-B-TESTING';

    public readonly StartAppWebDeviceId = 'FIELD-START-APP-WEB-DEVICE-ID';

    public readonly StartAppCrmQuoteId = 'FIELD-START-APP-CRM-QUOTE-ID';

    public readonly StartAppPartnerCode = 'FIELD-START-APP-PARTNER-CODE';

    public readonly StartAppPartnerContractNumber = 'FIELD-START-APP-PARTNER-CONTRACT-NUMBER';

    public readonly StartAppPartnerOrgNumber = 'FIELD-START-APP-PARTNER-ORG-NUMBER';

    public readonly StartAppPartnerOrgName = 'FIELD-START-APP-PARTNER-ORG-NAME';

    public readonly StartAppPartnerOrgType = 'FIELD-START-APP-PARTNER-ORG-TYPE';

    public readonly StartAppCUCode = 'FIELD-START-APP-CU-CODE';

    public readonly StartAppCUContractNumber = "FIELD-START-APP-CU-CONTRACT-NUMBER';

    public readonly StartAppCUOrgNumber = 'FIELD-START-APP-CU-ORG-NUMBER';

    public readonly StartAppAnalyticsSource = 'FIELD-START-APP-ANALYTICS-SOURCE';

    public readonly StartAppAnalyticsMedia = 'FIELD-START-APP-ANALYTICS-MEDIA';

    public readonly StartAppAnalyticsCampaign = 'FIELD-START-APP-ANALYTICS-CAMPAIGN';

    public readonly StartAppAnalyticsContent = 'FIELD-START-APP-ANALYTICS-CONTENT';

    public readonly StartAppAnalyticsKeyword = 'FIELD-START-APP-ANALYTICS-KEYWORD';

    public readonly StartAppChannel = 'FIELD-START-APP-CHANNEL'; /I [ Web, Phone, ConsumerSalesVSign, ConsumerSalesESign 1

    public readonly StartAppBestTimeToCall = 'FIELD-START-APP-BEST-TIME-TO-CALL'; I/ [ Morning, Afternoon, Evening, AM, PM J

    public readonly StartAppUnderwritingClass = 'FIELD-START-APP-UNDERWRITING-CLASS'; //underwriting class passed in at start of application [ Standard, StandardTobacco, StandardNonTobacco 1

    public readonly StartAppAgentId = 'FIELD-START-APP-AGENT-ID';

    public readonly StartAppOfferAgentId = 'FIELD-START-APP-OFFER-AGENT-ID';

    public readonly StartAppExternalTrackingId = 'FIELD-START-APP-EXT-TRACKING-ID';

    public readonly StartAppApplicationSource = 'FIELD-START-APP-APPLICATION-SOURCE';

    public readonly StartAppAgentSite = 'FIELD-START-APP-AGENT-SITE';

    public readonly StartAppMarketingSequenceNumber = 'FIELD-START-APP-MARKETING-SEQ-NUM';

    public readonly StartAppReplacementIndicator = 'FIELD-START-APP-REPLACEMENT-IND'; // ["true", "false"]

    public readonly CoBrandingContractNumber = 'FIELD-COBRANDING-CONTRACT-NUMBER';

    public readonly CoBrandingOrgNumber = 'FIELD-COBRANDING-ORGANIZATION-NUMBER';

    public readonly CoBrandingMarketingName = 'FIELD-COBRANDING-MARKETING-NAME';

    public readonly CoBrandinglLegalName = 'FIELD-COBRANDING-LEGAL-NAME';

    public readonly CoBrandingWebSite = 'FIELD-COBRANDING-WEB-SITE';

    public readonly CoBrandingPhone = 'FIELD-COBRANDING-PHONE';

    public readonly CoBrandingAddrLine1 = 'FIELD-COBRANDING-ADDR-LINE-1';

    public readonly CoBrandingAddrCity = 'FIELD-COBRANDING-ADDR-CITY';

    public readonly CoBrandingAddrState = 'FIELD-COBRANDING-ADDR-STATE';

    public readonly CoBrandingAddrZip = 'FIELD-COBRANDING-ADDR-ZIP';

    public readonly CreditcardPaymentFirstName = 'FIELD-PAYMENT-CC-FIRST-NAME'; I/ all of "name on card" before last " " separator

    public readonly CreditCardPaymentLastName = 'FIELD-PAYMENT-CC-LAST-NAME'; /I last part of "name on card" after last " " separator

    public readonly CreditcardPaymentNameoncCard = 'FIELD-PAYMENT-CC-NAME-ON-CARD'; I/ full "name on card" provided by user

    public readonly CreditCardPaymentMaskedNumber = 'FIELD-PAYMENT-CC-MASKED-NUMBER';

    public readonly CreditCardPaymentExpirationDate = 'FIELD-PAYMENT-CC-EXPIRATION-DATE';

    public readonly CreditCardPaymentCardType = 'FIELD-PAYMENT-CC-CARD-TYPE';

    public readonly CreditCardPaymentUid = 'FIELD-PAYMENT-CC-UID';

    public readonly CreditCardPaymentCustomerReferenceNumber = 'FIELD-PAYMENT-CC-CUSTOMER-REF-NUMBER'; 1I payment token

    public readonly CreditCardPaymentEncryptedReferenceNumber = 'FIELD-PAYMENT-CC-ENCRYPTED-REF-NUMBER'; 1/ TruStage encrypted payment token

    public readonly CreditCardPaymentTransactionGuid = 'FIELD-PAYMENT-CC-TRANSACTION-GUID';

    public readonly CreditCardPaymentTokenId = 'FIELD-PAYMENT-CC-TOKEN-ID';

    public readonly CreditCardMaxAttempts = 'FIELD-MAX-CARD-ATTEMPTS';

    public readonly RxAuthLink = 'FIELD-PRESCRIPTION-RECORD-AUTH';

    public readonly DisplayBannerUpcomingBirthday = 'DISPLAY-BANNER-UPCOMING-BIRTHDAY';

    public readonly TAWLEditCoverageAmount = 'FIELD-TAWL-EDIT-COVERAGE-AMOUNT';

    public readonly ShowStoliQuestions = 'FIELD-STOLI-QUESTIONS'; I/ show stoli questions in state disclosure section

    public readonly AgeOver65 = 'FIELD-AGE-0VER-65'; I/ true when applicant is over 65

    public readonly BuyersGuideState = 'FIELD-BUYERS-GUIDE-STATE'; I/ true when state (CA, GA, IL, WA, WI) requires buyer's guide for age >= 65

    public readonly IsCAState = 'FIELD-IS-CA-STATE'; I/ true when state is California

    public readonly IsGAState = 'FIELD-IS-GA-STATE'; I/ true when state is Georgia

    public readonly IsILWAWIState = 'FIELD-IS-ILWAWI-STATE'; I/ true when state is IL, WA, or WI

    public readonly IsMEState = 'FIELD-IS-ME-STATE'; I/ true when state is Maine

    public readonly IsPAState = 'FIELD-IS-PA-STATE'; I/ true when state is Pennsylvania

    public readonly AdboDisclosureConsent = 'FIELD-ADBO-DISCLOSURE-CONSENT'; // email delivery consent for ADBO states

    public readonly PaDisclosureConsent = 'FIELD-PA-DISCLOSURE-CONSENT'; // email delivery consent for PA state

    public readonly MeBuyersGuideDisclosureConsent = 'FIELD-ME-BUYERS-GUIDE-DISCLOSURE-CONSENT'; I/ email delivery consent for ME state

    public readonly AppReviewEmailDeliveryAddress = "FIELD-APPREVIEW-EMAIL-DELIVERY-ADDRESS'; I/ email address the application PDF is delivered to for app review

    public readonly BuyersGuideDisclosure = 'FIELD-BUYERS-GUIDE-DISCLOSURE'; // buyer's guide internet access consent for CA, GA, IL, WA, WI states

    public readonly ShowVerifyDetails = 'FIELD-VERIFY-DETAILS'; // show verify details section

    public readonly StoliQuestion1 = 'FIELD-STOLI-QUESTION-1';

    public readonly StoliQuestion2 = 'FIELD-STOLI-QUESTION-2';

    public readonly StoliQuestion3 = 'FIELD-STOLI-QUESTION-3';

    public readonly ReplacementNoticeAcknowledgement = 'FIELD-REPLACEMENT-NOTICE-FLORIDA'; 1I acknowledgement of replacement notice for FL applications

    public readonly NaicExistingInsurance = 'FIELD-NAIC-EXISTING-INSURANCE';

    public readonly NaicNoticeDelivery = 'FIELD-NAIC-NOTICE-DELIVERY';

    public readonly NaicDiscontinuingQuestion = 'FIELD-NAIC-DISCONTINUING-QUESTION';

    public readonly NaicFundsQuestion = 'FIELD-NAIC-FUNDS-QUESTION';

    public readonly NonNaicExistingInsurance = 'FIELD-NON-NAIC-EXISTING-INSURANCE';

    public readonly NonNaicDiscontinuingQuestion = 'FIELD-NON-NAIC-DISCONTINUING-QUESTION';

    public readonly NonNaicFundsQuestion = 'FIELD-NON-NAIC-FUNDS-QUESTION';

    /**
     * The checkbox that indicates whether the consumer knows their surrender
     * value or not. Needed for Wyoming policies. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * existing policy this amount applies to, for example:
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-1
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-2
     *
     * The three possible values for this field are "true", "false", or
     * "unknown"
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly ExistingCoverageSurrenderCharge = (id: number): string =>
        `FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-${id}`;

    /**
     * The amount surrendered from an existing policy for this new policy.
     * Needed for Wyoming policies. This field *cannot* be used on it's own; you
     * must provide a -{num} suffix as well to indicate which existing policy
     * this amount applies to, for example:
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-1
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-2
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly ExistingCoverageSurrenderChargeAmount = (id: number): string =>
        `FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-${id}`;

    /**
     * The voice signature field that stores the access number. Used as part of
     * the agent VSign flow. This is the phone number we will call!
     */
    public readonly VoiceSignatureAccessNumber = 'FIELD-AUTH-ACCESS-NUMBER';

    /**
     * The voice signature field that stores the access code. Used as a part of
     * the agent VSign flow. This is the code that we will enter as part of the
     * phone call.
     */
    public readonly VoiceSignatureAccessCode = 'FIELD-AUTH-ACCESS-CODE';

    /**
     * The voice signature field that stores the ID. Used as a part of
     * the agent VSign flow. This is the ID that was returned to us from the
     * voice signature API.
     */
    public readonly VoiceSignatureID = 'FIELD-AUTH-ID';

    /**
     * The voice signature field that stores the voice session status. Used as a part of
     * the agent VSign flow. This is the status of the current session.
     */
    public readonly VoiceSignatureStatus = 'FIELD-AUTH-STATUS';

    /**
     * The voice signature field that stores the voice session curerrent status. Used as a part of
     * the agent VSign flow. This is the status of the current session.
     */
    public readonly VoiceSignatureCallbackStatus = 'FIELD-AUTH-CALLBACK-STATUS';

    /**
     * The privacy notice field on the voice signature ending page.
     */
    public readonly VoiceSignaturePrivacyNotice = 'FIELD-PRIVACY-NOTICE';

    /**
     * The initial disclosure field on the voice signature ending page.
     */
    public readonly VoiceSignatureInitialDisclosure = 'FIELD-DISCLOSURES-VOICE-SIGNATURE';

    /**
     * The signature field on the voice signature ending page.
     */
    public readonly VoiceSignatureSignature = 'FIELD-SIGNATURE';

    /**
     * The replacement questions field on the voice signature ending page.
     * Displays dynamic replacement notice text based on NAIC/Non-NAIC state and answers.
     */
    public readonly ReplacementQuestions = 'FIELD-REPLACEMENT-QUESTIONS';
}

export const dataFieldInventory = new DataFieldInventory();

```
<!-- CODESCAN_FILE_END -->

---

### 73. `InsuranceApp/src/models/InsuranceApp.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceApp.ts" type=".ts" size="2030" lines="59" chars="2030" startLine="4627" endLine="4689" -->
```ts
//
// Insurance Application full record (this should NEVER be returned in a REST response)
//
import type { CustomProgressRuleResult } from '../utils/progress/CustomProgressRuleResult.js';
import type  Tokensubstitution ] from '../utils/TemplateTokenutils.js';
import type { Progress } from './components/Progress.js';
import { InsuranceAppInfo } from './InsuranceInfo.js';
import type { InsuranceSegment } from './InsuranceSegment.js';

export class InsuranceApplication extends InsuranceAppInfo {
    public insuranceAppDataValues: string; I/ JSON string of data values

    public insuranceAppTemplateDatavalues: string; // JSoON string of template default data values (for reset)

    public progressJSON: string: II JSON string of insurance progress

    public lastUpdated: string;

    public createdBy: string;

    public updatedBy: string;

    public currentSection: number;

    public currentSegment: number;

    public currentSegmentCode: string;

    public currentProgItemCode: string;

    public insuranceAppTemplateId: string; // internal reference only (for selecting segment templates)

    public progress: Progress; // insurance progress JSON object

    public segments: InsuranceSsegment[] = [; II collection of insurance segments

    public idleDays: number = O; Il number of days insurance app can be left in "In Progress" state before being set to "Idle"

    public expireDays: number = O; // number of days insurance app can be left in "In Progress" state before being "Abandoned"

    public coreProductSpecificationJSON: string;

    public submitCount: number = O; /I number of times the app was submitted to LOS Adapter

    public tokenSubstitutions: TokenSubstitution[];

    public traversalSequence: string[];

    public customRulesCache: Map<string, CustomProgressRuleResult>;

    public primaryGroupValue?: string;

    public secondaryGroupValue?: string;

    public formStructureVersion: number;

    public cobrandContractNumber?: string; // CoBrand_Contract_Number from database
}

```
<!-- CODESCAN_FILE_END -->

---

### 74. `InsuranceApp/src/models/InsuranceAppResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceAppResponse.ts" type=".ts" size="2034" lines="50" chars="2034" startLine="4695" endLine="4748" -->
```ts
//
// Insurance Application response record
//

import type { InsuranceAppDataValue } from './components/InsuranceAppDataValue.js';
import type { InsuranceFormInfo } from './components/InsuranceFormInfo.js';
import type { ProductInfo } from './components/ProductInfo.js';
import type { Progress } from './components/Progress.js';
import type { InsuranceSegmentJsonObj } from './InsuranceSegmentJsonObj.js';
import type { ExternalApplication } from './components/ExternalApplication.js';
import type { AppResult } from './AppResult.js';

export class InsuranceApplicationResponse {
    public insuranceAppId: string: // [READ-ONLY] DLX internal reference ID for Insurance Application

    public consumerId: string = null;

    public memberNumber: string = null;

    public coreProduct: ProductInfo; II [READ-ONLY]

    public insuranceForm: InsuranceFormInfo; // [READ-ONLY]

    public recordstate: string; I/ [READ-ONLY] Record state for the Insurance Application. "In Progress", "Abandoned", "Pending Decision", etc

    public insuranceAppVersion: number = 1; // [READ-ONLY] Version of Insurance Application JSON

    public complete: boolean = false; I/ [READ-ONLY] Indicator if all segments of application are complete

    SubmitbWvtedate: string nui[READONLTimestampof when the Appicationwas

    public createdDate: string; I/ [READ-ONLY] Timestamp of when the Application was first started

    public progress: Progress; // [READ-ONLY] insurance progress JSON object

    public segments: InsurancesegmentJsonobjl] = []; I/ collection of insurance segment JSON objects

    public encryptedLastFourSSN: string; I/ encrypted last four of SSN from InsuranceAppEncryptedLastFour

    public lastUpdated: string; I/ [READ-ONLY] Timestamp of when the Application was last updated

    public dataValues?: InsuranceAppDataValue[]; Il collection of insurance app data values

    public externalApp: ExternalApplication;

    public sessionId: string;

    public appResult?: AppResult;
}

```
<!-- CODESCAN_FILE_END -->

---

### 75. `InsuranceApp/src/models/InsuranceAppStartRequest.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceAppStartRequest.ts" type=".ts" size="2487" lines="69" chars="2487" startLine="4754" endLine="4826" -->
```ts
export interface InsuranceAppStartRequest {
    quoteRequest: LifeQuoteRequest;
    chosenProduct: LifeQuoteProduct;
    chosenQuote: LifeQuoteCoverageOption;
    chosenPremium: {
        amount: number;
        frequency: string;
    };
    quoteOptions: string;
}

export interface LifeQuoteCoverageOption {
    productCode: string;
    coverage: number;
    premium: {
        amount: number;
        frequency: string;
    }[];
}

export interface LifeQuoteProduct {
    productCode: string; I/ Product Code for product being offered.
    displayName: string; // example: "SIT"
    productType: string; // example: "Term"
    productCategory: string; I/ example: "Simplified Issue Term"
    lineOfBusiness: string; // example: "Life"
    productDescription: string; I/ example: "SI Term to Age 80"
    coverageOptions: LifeQuoteCoverageOption[];
    billingOptions: {
        billingMethodCode: string;
        billingFrequencies: string[];
    }[];
    errors: { code: string; description: string }[l:
    isApplyOnline: boolean;
}

export interface QuoteOption {
    monthlyCost: number;
    coverage: number;
    annual: number;
    quarterly: number;
    semiannual: number;
    productCode: string;
}

export interface LifeQuoteRequest {
    serviceProvider?: string; I/ Service Provider to use (optional). Defaults to "TruStage", the only option at the moment.
    productCode: string; I/ Product Code to quote (required).
    contractNumber?: string; // TruStage contract number of credit union to attribute application to (require, but can be blank).
    partnerCode?: string;
    organizationId?: string; I/ (require, but can be blank)
    requestingSystemName?: string;
    channel?: string; I/ Channel applied thru (use "Online" not "WEB", or "Telephone") (defaults to "Online").
    stateAbbr?: string: // two letter state abbreviation (required if no zip code provided).
    zipCode?: string; 1/ 5 digit zip code (required if no state abbreviation provided).
    dateOfBirth: string; I/ date of birth [YYYY-MM-DD] (required).
    sexAtBirth: string; // sex at birth ["M" for male, "F" for female] (required).
    tobaccoUse?: boolean; // does the applicant use tobacco products [Yes/No] (optional).
    coverageInterval?: number;
    minCoverage?: number;
    maxCoverage?: number;
    billingMethod?: number;
}

export interface LifeQuoteResponse {
    quotes: LifeQuoteProduct[];
    state: string;
}

```
<!-- CODESCAN_FILE_END -->

---
## 76. 'InsuranceApp/src/models/InsuranceAppStates.ts'
### 76. `InsuranceApp/src/models/InsuranceAppStates.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceAppStates.ts" type=".ts" size="681" lines="23" chars="681" startLine="4832" endLine="4858" -->
```ts
export const APP_STATE_STARTED = 'Started';
export const APP_STATE_IN_PROGRESS = 'In Progress';
export const APP_STATE_EXPIRED = 'Expired';
export const APP_STATE_CANCELED = 'Canceled'; I/ canceled by user
export const APP_STATE_SUBMITTED = 'Submitted';
export const APP_STATE_SUCCESS = 'Success';
export const APP_STATE_PENDING = 'Pending';
export const APP_STATE_RATE_LIMIT_REACHED = 'Rate Limit Reached';

export type InsuranceAppState =
    I 'Started'
    I 'In Progress'
    I 'Submitted'
    —'success'
    |'Pending'
    |'Declined'
    丨'Halted'
    |'Abandoned'
    |'Expired'
    |'Canceled'
    | 'Under Review*
    I 'Rate Limit Reached';

```
<!-- CODESCAN_FILE_END -->

---

### 77. `InsuranceApp/src/models/InsuranceBasic.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceBasic.ts" type=".ts" size="1007" lines="23" chars="1007" startLine="4864" endLine="4890" -->
```ts
// Minimal basic information about a insurance application
//

export class InsuranceAppBasic {
    public id: string; /I [READ-ONLY] DLX internal reference ID for Insurance Application

    public coreProductId: string; I/ [READ-ONLY] DLX internal reference ID for Core Product

    public insuranceFormId: string; /I [READ-ONLY] DLX internal reference ID for the Insurance Form used

    public consumerId: string; // [READ-ONLY] DLX internal reference ID for the applicant

    public recordState: string; I/ [REQUIRED] Record state for the Insurance Application.Should be "Draft" or "Pending"

    public complete: boolean; // [READ-ONLY] Indicator if all segments of application are complete

    public version: number; I/ [READ-ONLY] Version of Insurance Application JSON

    public submittedDate: string; I/ [READ-ONLY] Timestamp of when the Application was Submitted, if ever

    public lastUpdated: string; II [READ-ONLY] Timestamp of when the RECORD was last updated.
}

```
<!-- CODESCAN_FILE_END -->

---

### 78. `InsuranceApp/src/models/InsuranceInfo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceInfo.ts" type=".ts" size="4296" lines="116" chars="4296" startLine="4896" endLine="5015" -->
```ts
//
// Info about a insurance application, typically used to represent insurance applications in lists.
//
Il Does not include "lastupdated timestamp", needed for updates. You need to read the specific Insurance Application record to get that.
Il Does not include details, like current Insurance Progress, Insurance Data values, Sim Data/Rates, or Insurance Segment details.
//
import type { InsuranceAppDataValue } from './components/InsuranceApDatavalue.js';
import { InsuranceFormInfo } from './components/InsuranceFormInfo.js';
import { ProductInfo } from './components/ProductInfo.js';
import type { InsuranceAppState ↑ } from './InsuranceAppStates.is';

export class InsuranceAppInfo {
    public insuranceAppId: string: // [READ-ONLY] DLX internal reference ID for Insurance Application

    public consumerId: string = null;

    public memberNumber: string = null;

    public productCode: string = null;

    public coBrandingContractNumber: string = null;

    public coBrandingDisplayName: string = null;

    public coBrandingTrackingId?: string;

    public coBrandingInfoJSON?: string;

    public creditUnionContractNumber: string = null;

    public quoteJSON: string = null;

    public coreProduct: ProductInfo; II [READ-ONLY]

    public insuranceForm: InsuranceFormInfo; // [READ-ONLY]

    public recordstate: InsuranceAppstate; // [READ-ONLY] Record state for the Insurance Application

    public resultCode: number; // optional result code for exception paths/workflows

    public externalsystem: string = null; /I [READ-ONLY] Insurance External System

    public externalAppId: string = null; I/ [READ-ONLY] Insurance Application ID assigned by external system

    public externalAppStatus: string = null; I/ [READ-ONLY] Status of application in External System

    public externalAppSubStatus: string = null; // [READ-ONLY] Sub-Status of application in External System

    public externalBillingstatus: string = null; I/I [READ-ONLY] Billing Verification status in external system

    public externalInsuredstatus: string = null; I1I [READ-ONLY] Insured Identity Check status in external system

    public externalUnderwritingStatus: string = null; I/ [READ-ONLY] Underwriting Status in external system

    public insuranceAppVersion: number = 1; // [READ-ONLY] Version of Insurance Application JSON

    public complete: boolean = false; I/ [READ-ONLY] Indicator if all segments of application are complete

    public sectionsCount: number; I/ [READ-ONLY] Count of Sections in Application

    public sectionsComplete: number; Il [READ-ONLY] Count of Sections filled in by applicant

    public sectionsRequired: number; Il [READ-ONLY] Count of Sections required to be filled in

    public segmentsCount: number; I/ [READ-ONLY] Count of Segments in Application

    public segmentsComplete: number; Il [READ-ONLY] Count of Segments filled in by applicant

    public segmentsRequired: number; Il [READ-ONLY] Count of Segments required to be filled in

    public submittedDate: string = null; I/ [READ-ONLY] Timestamp of when the Application was Submitted, if ever

    public createdDate: string; I/ [READ-ONLY] Timestamp of when the Application was first started

    public lastUpdatedDate: string; /I [READ-ONLY] Timestamp of when the Application was last updated

    valueublic datavalues: InsuranceApDatavalue= undefined; collection of insurance app data

    public healthQuestionsJSON: string | undefined = undefined; // health questions for the application

    public insuranceAppFirstName: string;

    public insuranceAppLastName: string;

    public insuranceAppHashLastFourSSN: string;

    public insuranceAppEncryptedLastFourSSN: string;

    public insuranceAppEncryptedSSN: string;

    public primaryGroupValue?: string;

    public secondaryGroupValue?: string;

    public source?: string;

    public sessionToken?: string;

    public encryptedIpAddress?: string;

    public ipAddress?: string;

    public redirectId?: string;

    public redirectUseCnt: number = 0;

    public redirectUseLimit: number = 1;

    public lastActivityDate: string: I/ timestamp of last user activity on application

    constructor() {
        this.insuranceForm = new InsuranceFormInfo();
        this.coreProduct = new ProductInfo();
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 79. `InsuranceApp/src/models/InsuranceInfoInsuranceOfficer.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceInfoInsuranceOfficer.ts" type=".ts" size="727" lines="16" chars="727" startLine="5021" endLine="5040" -->
```ts
//
// InsuranceAppInfoInsuranceOfficer extension of InsuranceAppInfo to include insurance officer information
//

import { InsuranceApplication } from './InsuranceApp.js';

export class InsuranceAppInfoInsuranceOfficer extends InsuranceApplication {
    public insuranceOfficerEmail: string; 1/ JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-EMAIL

    public insuranceOfficerFirstName: string: II JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-FIRST-NAME

    public insuranceOfficerLastName: string; I/ JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-LAST-NAME

    public insuranceOfficerPhone: string; 1/ JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-PHONE
}

```
<!-- CODESCAN_FILE_END -->

---

### 80. `InsuranceApp/src/models/InsuranceSegment.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceSegment.ts" type=".ts" size="1212" lines="46" chars="1212" startLine="5046" endLine="5095" -->
```ts
//
// Insurance Segment record.  Each Insurance Application includes a list of at least one or more of these.
//

import type { InsuranceSegmentJsonObj } from './InsuranceSegmentJsonObj.js';

export class InsuranceSegment {
    public segmentId: string;

    public insuranceAppId: string;

    public sectionNumber: number;

    public segmentNumber: number;

    public segmentCode: string;

    public progressItemCode: string = null;

    public hidden: boolean; ll set true if segment should NOT be displayed to the consumer user

    public required: boolean; I/ set true if segment is required to be complete for applicationto be complete

    public completed: boolean; // set true if all required data fields in segment have values

    public visited: boolean = false; Il set true after segment has been displayed to the user

    public prefilled: boolean = false;

    public prefillSources: string = null;

    public segmentJSON: string;

    public confirmationExpositionJSON: string = null;

    public segmentHash: string = null;

    public lastUpdated: string;

    public createdBy: string = null;

    public updatedBy: string = null;

    public segmentJsonObj: InsuranceSegmentJsonObj;
}

```
<!-- CODESCAN_FILE_END -->

---

### 81. `InsuranceApp/src/models/InsuranceSegmentJsonObj.ts`
<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceSegmentJsonObi.ts" type=",ts" -->
<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceSegmentJsonObj.ts" type=".ts" size="1815" lines="66" chars="1815" startLine="5101" endLine="5170" -->
```ts
//
// Insurance Segment JSON Object
//

import type { Exposition } from './components/Exposition.js';
import type { FieldGroup } from './components/FieldGroup.js';
import type { ProgressTo } from './components/ProgressTo.js';

export class InsuranceSegmentJsonObj {
    public segmentId: string;

    public insuranceAppId: string;

    public sectionNumber: number;

    public segmentNumber: number;

    public segmentCode: string;

    public progressItemCode: string;

    public segmentTitle: string;

    public navigationTitle: string;

    public parentSegmentCode: string;

    public hidden: boolean; ll set true if segment should NOT be displayed to the consumer user

    public required: boolean; I/ set true if segment is required to be complete for applicationto be complete

    public isComplete: boolean; l/ set true if all required data fields in segment have values

    public readOnly: boolean = false;

    public visited: boolean = false; Il set true after segment has been displayed to the user

    public isRedirect: boolean = false; // set true if segment is for redirecting only (NOT

    public shouldAlwaysVisit: boolean = false; I/ set to true if seekToEnd navigation should stop on this segment

    public prefilled: boolean = false;

    public prefillSources: string = null;

    public segmentJSON: string;

    public confirmationExpositionJSON: string = null;

    public lastUpdated: string;

    public createdBy: string = null;

    public updatedBy: string = null;

    public exposition: Exposition[];

    public progressTo: ProgressTo[];

    public fieldGroups: FieldGroup[];

    public optional: boolean = false;

    public captchaRequired: boolean; Il Indicates if this segment is protected by a CAPTCHA
}

```
<!-- CODESCAN_FILE_END -->

---

### 82. `InsuranceApp/src/models/InsuranceSummaryResponse.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/InsuranceSummaryResponse.ts" type=".ts" size="478" lines="14" chars="478" startLine="5176" endLine="5193" -->
```ts
//
// Insurance Application Summary response record
//

import type { InsuranceAppDataValue } from './components/InsuranceAppDataValue.js';
import type { Progress } from './components/Progress.js';
import { InsuranceAppInfo } from './InsuranceInfo.js';

export class InsuranceSummaryResponse extends InsuranceAppInfo {
    public dataValues: InsuranceAppDataValue[]; // collection of insurance app data values

    public progress: Progress; // insurance progress JSON object
}

```
<!-- CODESCAN_FILE_END -->

---

### 83. `InsuranceApp/src/models/LogData.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/LogData.ts" type=".ts" size="48" lines="2" chars="48" startLine="5199" endLine="5204" -->
```ts
export type LogData = Record<string, unknown>;

```
<!-- CODESCAN_FILE_END -->

---

### 84. InsuranceApp/src/models/NavigationModes.ts

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/NavigationModes.ts" type=".ts" size="68"lines="3" chars="68" startLine="5210" endLine="5216" -->
  'ts
export const MODE_NONE = 'none';
export const MoDE_SAVE = 'save';

```
<!-- CODESCAN_FILE_END -->

---

### 85. ‘InsuranceApp/src/models/NavigationRequest.ts

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/NavigationRequest.ts" type=".ts" size="376" lines="18" chars="376" startLine="5222" endLine="5243" -->
   e="376" lines="18" chars="376" startline="5222" endline="5243" -->
   ts

export class NavigationRequest {
    public mode?: string:

    public action: string;

    public currentSection?: number;

    public currentSegment?: number;

    public requestedSection?: number;

    public requestedSegment?: number;

    public dataValues?: InsuranceAppDataValue[];
}

```
<!-- CODESCAN_FILE_END -->

---

### 86. `InsuranceApp/src/models/ReadOnlySegmentCode.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/models/ReadOnlySegmentCode.ts" type=".ts" size="568" lines="12" chars="568" startLine="5249" endLine="5264" -->
```ts
Il enum for segment codes that are underwriting-sensitive and will be set to readOnly mode oncethey are completed

export enum ReadOnlySegmentCode {
    PERSONAL_INFO = 'SEGMENT-PERSONAL-INFO',
    HEALTH_QUESTIONS = 'SEGMENT-HEALTH-QUESTIONS',
    HEALTH_QUESTIONS_CONTINUED = ''SEGMENT-HEALTH-QUESTIONS-CONTINUED',
    REVIEW_APPLICATION = 'SEGMENT-REVIEW-APPLICATION',
}

Il export these all as an array so that the controller doesn't have to then hardcode this same list
export const READ_ONLY_ON_COMPLETE_SEGMENTS = Object.values(ReadOnlySegmentCode);

```
<!-- CODESCAN_FILE_END -->

---

### 87. `InsuranceApp/src/orchestrators/__tests__/ApplicationOrchestrator.private.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/orchestrators/__tests__/ApplicationOrchestrator.private.test.ts" type=".ts" size="50725" lines="1140" chars="50725" startLine="5270" endLine="6413" -->
```ts
import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import hash from 'object-hash';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { appResultCode } from '../../models/AppResult.js';
import type { CasUpdateResult } from '../../models/CasupdateResult.is';
import { ipaApiClient } from '../../utils/InsuranceProviderAdapterApiClient.js';
import { responseBuilderWithAppResult } from '../../utils/ResponseBuilderWithAppResult.js';
import { dlxEncryptionApiClient } from '../../utils/DlxEncryptionApiClient.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { progressUpdater } from '../../utils/progress/ProgressUpdater.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';
import { insuranceAppUtils } from '../../utils/InsuranceAppUtils.js';
import { productConfigUtils } from '../../utils/ProductConfigUtils.js';
import { dlxProductMgmtApiClient } from '../../utils/DlxProductMgmtApiClient.js';
import { dlxAppFormMgmtApiClient } from '../../utils/DlxAppFormMgmtApiClient.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { entityStateHubProducer } from '../../eventhub/EntityStateHubProducer.js';
import { AppExperience } from '../../models/AppExperience.js';

const insuranceAppControllerUtils = {
    addExternalAppInfo: jest.fn(),
    addExternalAppBanners: jest.fn(),
    addGoogleAnalyticsData: jest.fn(),
};
const realInsuranceAppControllerUtils = await import('../../utils/InsuranceAppControllerUtils.js');
jest.unstable_mockModule('../../utils/InsuranceAppControllerUtils.js', () => ({
    ...realInsuranceAppControllerUtils,
    ...insuranceAppControllerUtils.
}));

const {
    testOnlyBuildResponseFromInsuranceApp.
    applyHealthQuestionsReadOnlyLock,
    checkCasAppStatuses.
    checkLockSensitiveFields,
    checkVoiceVendorAvailable,
    authorizationSegmentSubmitHandling.
    updateAuthorizationSegment,
    createInsuranceApp,
    saveInsuranceAppSegments,
    getIPAddress.
} = await import('../ApplicationOrchestrator.js');

describe('ApplicationOrchestrator - private functions', () => {
    dotenv.config({ quiet: true 1);

    beforeEach(() => {
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    test('updateAuthorizationSegment - stops after permissions failure', async () => {
        const insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const permissionsResult = {
            appResultCode: appResultCode.RC_SYSTEM_FAIL,
            updateQuote: false,
        } as CasUpdateResult;
        const updatePermissions = jest
            .spyOn(ipaapiClient, 'updatePermissions')
            .moCkResolvedValueOnce(permissionsResult);
        const updateTermsAndConditions = jest.spyOn(ipaApiClient, 'updateTermsAndConditions');

        const result = await updateAuthorizationSegment(insuranceApp, dataFieldsMap, 'corr-1', {});

        expect(result).toBe(permissionsResult);
        expect(updatePermissions).toHaveBeenCalledTimes(1);
        expect(updateTermsAndConditions).not.toHaveBeenCalled();
    });

    test('updateAuthorizationSegment - updates terms after permissions succeed', async () => {
        const insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const permissionsResult = {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        } as CasUpdateResult;
        const termsResult = {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        } as CasUpdateResult;
        const updatePermissions = jest
            .spyOn(ipaApiClient, 'updatePermissions')
            .moCkResolvedValueOnce(permissionsResult);
        const updateTermsAndConditions = jest
            .spyOn(ipaApiClient, 'updateTermsAndConditions')
            .mockResolvedValueOnce(termsResult);

        const result = await updateAuthorizationSegment(insuranceApp, dataFieldsMap, 'corr-1', {});

        expect(result).toBe(termsResult);
        expect(updatePermissions).toHaveBeenCalledTimes(1);
        expect(updateTermsAndConditions).toHaveBeenCalledTimes(1);
    });

    // buildResponseFromInsuranceApp (health lock behavior)
    // ----------------------------------------------------------------

    test('buildResponseFromInsuranceApp - locks answered health segment and keeps submit enabled', async ()=> {
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppUtils, 'setDataFieldsInResponseSegment').mockImplementationonce() => undefined);
        jest.spyOn(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationOnce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppBanners').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-1';
        insuranceApp.consumerId = 'consumer-1';
        insuranceApp.memberNumber = 'member-1';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'Whole' } as any:
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordState = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            currentProgItemCode: 'PI-1',
            progressItemList: [],
        } as any:

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-1',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value: 'true',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        } as any:

        const requestContext = {
            corrId: 'corr-1',
            tenantId: 'tenant-1'.
            insuranceApp,
        } as any:

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
                [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        );

        const questionField = resp.segment.fieldGroups[0].dataFields[0];
        const submitField = resp.segment.fieldGroups[1].dataFields[0];

        expect(resp.segment.readOnly).toBe(true);
        expect(questionField.disabled).toBe(true);
        expect(submitField.disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - keeps continued health segment editable when unanswered', async () => {
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppUtils, 'setDataFieldsInResponseSegment').mockImplementationonce() => undefined);
        jest.spyOn(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationOnce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppBanners').mockImplementationonce() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-2';
        insuranceApp.consumerId = 'consumer-2';
        insuranceApp.memberNumber = 'member-2';
        insuranceApp.coreProduct = { type: 'Life', subtype: "Whole' } as any:
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordState = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.progress = {
            currentSection: 2,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
            currentProgItemCode: 'PI-2',
            progressItemList: [],
        } as anyi

        const nextSegment = {
            sectionNumber: 2,
            segmentNumber: 1,
            progressItemCode: 'PI-2',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields: [
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-2',
                            value:·     `,
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields: [
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS-CONTINUE',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        } as any;

        const requestContext = {
            corrId: 'corr-2',
            tenantId: 'tenant-1'.
            insuranceApp,
        } as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
                [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        );

        const questionField = resp.segment.fieldGroups[0].dataFields[0];

        expect(resp.segment.readOnly).not.toBe(true);
        expect(questionField.disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock non-health segment', async () => {
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppUtils, 'setDataFieldsInResponseSegment').mockImplementationonce() => undefined);
        jest.spyOn(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationOnce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppBanners').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-3';
        insuranceApp.consumerId = 'consumer-3';
        insuranceApp.memberNumber = 'member-3';
        insuranceApp.coreProduct = { type: 'Life', subtype: "Whole' } as any:
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordState = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.progress = {
            currentSection: 1,
            currentSegment: 3,
            currentSegmentCode: 'SEGMENT-PERSONAL-INFO',
            currentProgItemCode: 'PI-3',
            progressItemList: [],
        } as anyi

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 3,
            progressItemCode: 'PI-3',
            segmentCode: 'SEGMENT-PERSONAL-INFO',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-FIRST-NAME',
                            value: 'Jane',
                            disabled: false,
                        },
                    ],
                },
            ],
        } as any:

        const requestContext = {
            corrId: 'corr-3',
            tenantId: 'tenant-1'.
            insuranceApp,
        } as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
                [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        );

        const firstNameField = resp.segment.fieldGroups[0].dataFields[0];

        expect(resp.segment.readOnly).not.toBe(true);
        expect(firstNameField.disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock for DTC TAWL app', async () => {
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppUtils,
        jest.spyOn(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationOnce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppBanners').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-4';
        insuranceApp.consumerId = 'consumer-4';
        insuranceApp.memberNumber = 'member-4';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'Whole' } as any:
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordState = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            currentProgItemCode: 'PI-4',
            progressItemList: [],
        } as any:

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-4',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value: 'true',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields: [
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        } as any:

        const requestContext = {
            corrId: 'corr-4',
            tenantId: 'tenant-1'.
            insuranceApp,
        } as any:

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
                [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTC')],
            ]],
            false
        );

        expect(resp.segment.readOnly).not.toBe(true);
        expect(resp.segment.fieldGroups[0].dataFields[0].disabled).toBe(false);
        expect(resp.segment.fieldGroups[1].dataFields[0].disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock unanswered AA health segment', async () "
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppUtils,
        jest.spyOn(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationOnce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addExternalAppBanners').mockImplementationOnce(() => undefined);
        jest.spyOn(insuranceAppControllerUtils, 'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-5';
        insuranceApp.consumerId = 'consumer-5';
        insuranceApp.memberNumber = 'member-5';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'Term' } as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordState = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-TL-AA-HEALTH-QUESTIONS',
            currentProgItemCode: 'PI-5',
            progressItemList: [],
        } as any:

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-5',
            segmentCode: 'SEGMENT-TL-AA-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value:'",
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        } as any:

        const requestContext = {
            corrId: 'corr-5',
            tenantId: 'tenant-1'.
            insuranceApp,
        } as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
                [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        );

        expect(resp.segment.readOnly).not.toBe(true);
        expect(resp.segment.fieldGroups[0].dataFields[0].disabled).toBe(false);
        expect(resp.segment.fieldGroups[1].dataFields[0].disabled).toBe(false);
    });

    test('applyHealthQuestionsReadOnlyLock - locks answered raw health segment for agent app', "
        const segment = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups:[
                {
                    dataFields:[
                        { fieldCode: 'FIELD-HEALTH-QUESTION-MED-TOBACCO', value: 'true', disabled: false },
                        { fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS', disabled: false },
                    ],
                },
            ],
        };
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.ApplicationExperience.
                new InsuranceAppDataValue(dfi.ApplicationExperience, AppExperience.AGENT_ASSISTED),
            ],
        ]);

        applyHealthQuestionsReadOnlyLock(segment, dataFieldsMap);

        expect(segment.readOnly).toBe(true);
        expect(segment.fieldGroups[0].dataFields[0].disabled).toBe(true);
        expect(segment.fieldGroups[0].dataFields[1].disabled).toBe(false);
    });

    test('applyHealthQuestionsReadOnlyLock - locks the SITERM AA health segment for agent app',
        const segment = {
            segmentCode: 'SEGMENT-TL-AA-HEALTH-QUESTIONS',
            fieldGroups: [
                {
                    dataFields:[
                        { fieldCode: "FIELD-HEALTH-QUESTION-MED-TOBACCO', value: 'true'.disabled: false },
                        { fieldCode: "FIELD-SUBMIT-HEALTH-QUESTIONS', disabled: false },
                    ],
                },
            ],
        };
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.ApplicationExperience.
                new InsuranceAppDataValue(dfi.ApplicationExperience, AppExperience.AGENT_ASSISTED),
            ],
        ]);

        applyHealthQuestionsReadOnlyLock(segment, dataFieldsMap);

        expect(segment.readOnly).toBe(true);
        expect(segment.fieldGroups[0].dataFields[0].disabled).toBe(true);
        expect(segment.fieldGroups[0].dataFields[1].disabled).toBe(false);
    });

    // checkCasAppStatuses
    // ----------------------------------------------------------------

    test('checkCasAppStatuses - Prior Decline', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Declined';
        app.externalAppSubStatus = 'PriorApplication';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_PRIOR_DECLINED);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Invalid ACH or Credit Card', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Declined';
        app.externalAppSubStatus = 'InvalidACHorCreditCard';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_MAX_BILL_VERIFY);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Suspected Fraud', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Declined';
        app.externalAppSubStatus = 'SuspectedFraud';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - SuspectedFraudIdVerification', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Closed';
        app.externalInsuredStatus = 'SuspectedFraudIdentityVerification';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Max Coverage', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Closed';
        app.externalAppSubStatus = 'CoverageMaxedOut';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_COVERAGE_MAX);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Rx Decline', async () => {
        const url = 'https://trustage.com/rx-declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'Declined';
        app.externalAppSubStatus = 'RxDecline';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(
            dfi.StartAppUrlPrescriptionDecline,
            new InsuranceAppDataValue(dfi.StartAppUrlPrescriptionDecline, url)
        );

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_RX_CHECK_FAIL);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Decline Not Agent', async () => {
        const app = new InsuranceApplication();
        app.externalUnderwritingStatus = 'Declined';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTCC');

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_RX_CHECK_FAIL);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppStatuses - Decline Agent', async () => {
        const app = new InsuranceApplication();
        app.externalUnderwritingStatus = 'Declined';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).not.toBeDefined();
    });

    test('checkCasAppStatuses - User is NOT the applicant', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppur1DeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);
        dfMap.set(dfi.ApplicantCertification, new InsuranceAppDatavalue(dfi.Applicantcertification, 'false');

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_NOT_THE_INSURED);
        expect(result?.redirect).toEqual(true);
        expect(result?.redirectUrl).toEqual(url);
        expect(app.recordState).toEqual("Halted');
    });

    test('checkCasAppStatuses - No Rx Permission', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppurlDeclineRedirect, new InsuranceAppDatavalue(dfi.StartAppurlDeclineRedirect, url);
        dfMap.set(dfi.PrescriptionPermission, new InsuranceAppDatavalue(dfi.PrescriptionPermission, 'false');

        const result = await checkCasAppStatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_NO_RX_PERMISSION);
        expect(result?.redirect).toEqual(true);
        expect(result?.redirectUrl).toEqual(url);
        expect(app.recordState).toEqual("Halted');
    });

    // ----------------------------------------------------------------
    /I checkLockSensitiveFields
    // ----------------------------------------------------------------

    test('checkLockSensitiveFields - locked', async () => {
        const url = 'https://trustage.com';
        const requestValues: InsuranceAppDataValue[] = [];
        requestValues.push(new InsuranceAppDatavalue(dfi.CreditcardMaxAttempts, 'true');
        const appValues = new Map<string, InsuranceAppDataValue>();
        appValues.set(dfi.StartAppurlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppurlDeclineRedirect, url);

        const spyInfologger = jest.spyOn(logger, 'info');

        const result = checkLockSensitiveFields('1234', requestValues, appValues);

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('credit card max attempts reached'),
            expect.anything()
        );
        expect(result).toBeDefined;
        expect(result?.redirectUrl).toEqual(url);
    });

    // ----------------------------------------------------------------
    // checkVoiceVendorAvailable
    // ----------------------------------------------------------------

    test('checkVoiceVendorAvailable - vendor healthy returns undefined', async () => {
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [] },
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toBeUndefined();
    });

    test('checkVoiceVendorAvailable - vendor unhealthy returns BannerNotification', async () =>{
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toBeDefined();
        expect(result).toEqual({
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message: expect.stringContaining('please read the signature scripting').
            dismissable: false,
        });
    });

    test('checkVoiceVendorAvailable - getVoiceVendorStatus throws propagates error', async () "
        jest.spyon(ipaApiclient, 'getVoiceVendorstatus').mockRejectedValueonce(new Error('Network failure'));

        const res = mockResponse();
        await expect(checkvoicevendorAvailable('corr-123', res).rejects.toThrow('Network failure');
    });

    test('checkVoiceVendorAvailable - unhealthy vendor BannerNotification has all required fields', async () => {
        jest.spyOn(ipaapiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toHaveProperty('type', 'alert');
        expect(result).toHaveProperty('title', 'The conference line is currently unavailable.');
        expect(result).toHaveProperty('dismissable', false);
        expect(result).toHaveProperty('message');
        expect(result.message).toContain('Dial [608-665-8251]');
    });

    test('checkVoiceVendorAvailable - unhealthy vendor does not call BadRequest', async () => {
        jest.spyOn(ipaapiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        const res = mockResponse();
        await checkVoiceVendorAvailable('corr-123', res);

        expect(spyBadRequest).not.toHaveBeenCalled();
    });

    // ----------------------------------------------------------------
    // authorizationSegmentSubmitHandling
    // ----------------------------------------------------------------

    test('authorizationSegmentSubmitHandling - vendor unavailable returns BannerNotification', async()=>「
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, `testOp');

        expect(result).toEqual({
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message: expect.stringContaining('please read the signature scripting').
            dismissable: false,
        });
    });

    test('authorizationSegmentSubmitHandling - missing VoiceSignatureCallbackStatus returns BadRequest', async () => {
        jest.spyOn(ipaapiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [] },
        });
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');
        const spyWarnLogger = jest.spyOn(logger, `warn');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, `testOp');

        expect(result).not.toBe(true);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('VoiceSignatureCallbackStatus undefined or empty'),
            expect.objectContaining({ insuranceAppId: 'test-app-id' })
        );
        expect(spyBadRequest).toHaveBeenCalledWith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        );
    });

    test('authorizationSegmentSubmitHandling - empty VoiceSignatureCallbackStatus returns BadRequest', async () => {
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [I },
        });
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.VoicesignatureCallbackstatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, ''));

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, `testOp');

        expect(result).not.toBe(true);
        expect(spyBadRequest).toHaveBeenCalledWith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        );
    });

    test('authorizationSegmentSubmitHandling - AA with voice session but incomplete status returns BadRequest', async () => {
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [I },
        });
        jest.spyOn(ipaApiClient, 'getVoiceSession').mockResolvedValueOnce({
            payload: {
                id:'51624',
                status: 'COMPLETED',
                substatus: 'FAILED',
            },
        } as any);
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        dfMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, "51624'));
        dfMap.set(dfi.Voicesignaturecallbackstatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, ''));

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app,

        expect(result).not.toBe(true);
        expect(spyBadRequest).toHaveBeenCalledWith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        );
    });

    test('authorizationSegmentSubmitHandling - COMPLETE with empty substatus is treated as complete', async ()=> {
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [I },
        });
        jest.spyOn(ipaapiClient, 'getVoiceSession').mockResolvedValueOnce({
            payload: {
                id:'51657',
                status: 'COMPLETE',
                substatus: "",
            },
        } as any):

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        dfMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, '51657"));
        dfMap.set(dfi.VoicesignatureCallbackstatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, ''));

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, `testOp');

        expect(result).toBeUndefined();
expect(dfMap.get(dfi.VoiceSignatureCallbackStatus)?.value).toEqual('VoiceRecordingComplete');
    });

    test('authorizationSegmentSubmitHandling - valid VoiceSignatureCallbackStatus returns undefined', async () => {
        jest.spyOn(ipaApiClient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'UP', components: [I },
        });

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus.'VoiceRecordingComplete')
        );

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, `testOp');

        expect(result).toBeUndefined();
    });

    // ----------------------------------------------------------------
    // getIPAddress
    // ----------------------------------------------------------------

    describe('getIPAddress', () =>{
        const mockRequest = (ip: string): MicroserviceRequest => {
            return { ip } as unknown as MicroserviceRequest;
        };

        test('IPv4 address returns cleaned IP and encrypted value', async () => {
            const encryptedValue = 'encrypted-ipv4';
            jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-ipv4', mockRequest('192.168.1.100'));

            expect(result.ipAddress).toEqual('192.168.1.100');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeencCalledwith('corr-ipv4', '192.168.1.100', undefined);
        });

        test('IPv6 address returns IPv6 string and encrypted value', async () => {
            const encryptedValue = 'encrypted-ipv6';
            jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-ipv6', mockRequest('2001:db8:1'));

            expect(result.ipAddress).toEqual(°2001:db8::1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeencCalledwith('corr-ipv6', *2001:db8:1', undefined);
        });

        test('IPv4-mapped IPv6 address converts to IPv4', async () => {
            const encryptedValue = 'encrypted-mapped';
            jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-mapped', mockRequest('::ffff:10.0.0.1'));

            expect(result.ipAddress).toEqual('10.0.0.1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeencCalledwith('corr-mapped', *10.0.0.1', undefined);
        });

        test('encryption client is called with correlationId and cleaned IP', async () => {
            jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce('enc-value');

            await getIPAddress('corr-verify', mockRequest('172.16.0.1'));

            expect(dlxEncryptionApiClient.encryptIdInfo).toHaveBeenCalledTimes(1);
            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeencCalledwith('corr-verify', '172.16.0.1', undefined);
        });

        test('IPv6 l0opback ::1 maps to 127.0.0.1', async () => {
            const encryptedValue = 'encrypted-loopback';
            jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-loopback', mockRequest('::1'));

            expect(result.ipAddress).toEqual('127.0.0.1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeencCalledwith('corr-loopback', '127.0.0.1', undefined);
        });
    });

    // ----------------------------------------------------------------
    // createInsuranceApp - AA (direct orchestrator call)
    // ----------------------------------------------------------------

    test('createInsuranceApp - AA does not create session token and returns fid/rid', async () "
        const correlationId = 'c2c14462-3f8e-4243-8462-a06f3c7863f5';

        const mockRequest = (): MicroserviceRequest => {
            return {
                correlationId,
                header: jest.fn(),
                query: {},
                params: {},
                body: { productCode: '2016 SITERM80' },
                ip: '127.0.0.1',
            } as unknown as MicroserviceRequest;
        };

        const req = mockRequest();
        const rsp = mockResponse();
        const templateApp = new InsuranceApplication();
        templateApp.sessionToken = undefined;

        const savedApps: InsuranceApplication[] = [];

        jest.spyOn(dlxProductMgmtApiClient, 'getCoreProductConfigForValue').mockResolvedValueOnce({});
        jest.spyOn(dlxAppFormMgmtApiClient, 'getFormIdForProduct').mockResolvedValueOnce('form-id-1");
        jest.spyOn(insuranceAppRepo, 'getInsuranceAppFromTemplateAsync').mockResolvedValueOnce(templateApp);
        jest.spyOn(insuranceSegmentRepo,
        jest.spyOn(progressUpdater, 'updateProgressOnStart').mockResolvedValueOnce();
        jest.spyOn(insuranceAppService, `verifyRequiredAppFields').mockReturnValueOnce(undefined);
        jest.spyOn(insuranceAppService, 'validateAppFields').mockReturnValueOnce(undefined);
        jest.spyOn(productConfigUtils, 'createMapOfSpecificationValues').mockReturnValueOnce(new Map());
        jest.spyOn(insuranceAppService, 'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
        jest.spyOn(insuranceAppService, 'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined);
        jest.spyon(insuranceAppservice, 'getQuoteForApp').mockResolvedvalueonce{();
        jest.spyon(insuranceAppService, 'validateRiderFields').mockReturnvValueonce(undefined);
        jest.spyOn(ipaApiClient, 'getRawHealthQuestions').mockResolvedValueOnce({
            result: { code: 0},
            payload: {
                questions: [{ code: 'code1', answerType: 'yes-no' }],
            },
        });
        jest.spyOn(ipaapiClient, 'createApp').mockResolvedValueOnce(undefined);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValueOnce(1);
        jest.spyOn(entityStateHubProducer, 'publishEvent').mockResolvedValueOnce();
        jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationOnce((corrId,
            savedApps.push(app);
            return Promise.resolve(1);
        });

        await createInsuranceApp(req, rsp, AppExperience.AGENT_ASSISTED, 'createInsuranceApp', {
            correlationId,
            tenantId: 'tenant-id-1',
            schema: 'T04811978',
            contractNumber: 'TEST1234',
            tenantLegalName: 'Julio',
            tenantDefaultZip: '53703',
        });

        expect(savedApps).toHaveLength(1);
        expect(savedApps[0].sessionToken).toBeUndefined();
        expect(rsp.status).toHaveBeenCalledWith(200);
        expect(rsp.send).toHaveBeenCalledWith(
            expect.objectContaining({
                fid: expect.any(String),
                rid: expect.any(String),
            }]
        );
    });

    // ----------------------------------------------------------------
    // saveInsuranceAppSegments
    // ----------------------------------------------------------------

    test('saveInsuranceAppSegments - segment hash comparison only saves changed segments', async()=>
        const insuranceApp = new InsuranceApplication();
        insuranceApp.sessionToken = '1';
        insuranceApp.insuranceAppId = '222222-222-4444-999-222222222';

        insuranceApp.segments = [
            {
                segmentCode: 'SEG-1',
                segmentHash: 'Unmatched_Hash',
            } as unknown as InsuranceSegment,
            {
                segmentCode: 'SEG-2',
                segmentHash: hash({ segmentCode: 'SEG-2' }, { unorderedArrays: true, unorderedObjects: true }).
            } as unknown as InsuranceSegment,
        ];

        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockImplementation(
            (corrId, schema, insuranceSegments) => {
                expect(insuranceSegments.length).toBe(1);

                const expectedHash = hash({ segmentCode: 'SEG-1' }, { unorderedArrays: true, unorderedObjects: true });
                expect(insuranceSegments[0].segmentHash).toBe(expectedHash);

                return Promise.resolve(1);
            }
        );

        await saveInsuranceAppSegments("', ', insuranceApp);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 88. `InsuranceApp/src/orchestrators/__tests__/ApplicationOrchestrator.voiceResume.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/orchestrators/__tests__/ApplicationOrchestrator.voiceResume.test.ts" type=".ts" size="17263" lines="396" chars="17263" startLine="6419" endLine="6818" -->
```ts
import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { AppExperience } from '../../models/AppExperience.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { VoicesessionEventType } from '../../models/voice/UupdatevoicesessionCallbackRequest.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { dlxTenantApiClient } from '../../utils/DIxTenantApiClient.js';
import { ipaApiClient } from '../../utils/InsuranceProviderAdapterApiClient.js';
import { insuranceAppUtils } from '../../utils/InsuranceAppUtils.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { progressUpdater } from '../../utils/progress/ProgressUpdater.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';

// SegmentNavigator exposes arrow-function class properties, so the module is
// mocked rather than spying on the prototype.
const mockNavSettings: { value: any } = { value: undefined };
jest.unstable_mockModule('../../utils/navigation/SegmentNavigator.js', () => ({
    SegmentNavigator: jest.fn().mockImplementation(() => ({
        getNavSettingsForCurrentSegment: () => mockNavSettings.value,
    })],
}));

const { readInsuranceApp } = await import('../ApplicationOrchestrator.js');

const ORG_CONTRACT = 'ORG12345';
const AGENT_ID = 'agent-1';
const VOICE_SEGMENT_CODE = 'SEGMENT-VOICE-SIGNATURE';

describe('ApplicationOrchestrator - agent-assisted voice signature resume', () => {
    let forcedFlag: string | undefined;

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest =>
        ({
            correlationId: 'corr-1',
            header: jest.fn() => undefined),
            query: {},
            params: {},
            body: {},
        1) as unknown as MicroserviceRequest;

    const buildDataValues = (overrides: Record<string, string | undefined> = {}): string => {
        const values: Record<string, string | undefined> = {
            [dfi.ApplicationExperience]: 'AA',
            [dfi.StartAppPartnerContractNumber]: ORG_CONTRACT.
            [dfi.StartAppAgentId]: AGENT_ID.
            ...overrides,
        };

        return JSON.stringify(
            Object.entries(values)
                .filter(([, valuel) => value !== undefined)
                .map(([fieldCode, value]) => ({ fieldCode, value }))
        );
    };

    Il A segment whose parsed JSON identifies it as the voice signature segment.
    const buildVoiceSegment = () =>
        ({
            sectionNumber: 2,
            segmentNumber: 1,
            segmentCode: VOICE_SEGMENT_CODE,
            segmentJSON: JSON.stringify({
                segmentCode: VOICE_SEGMENT_CODE,
                sectionNumber: 2,
                segmentNumber: 1,
            }],
        }) as any:

    const buildOrdinarySegment = () =>
        ({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-APPLICANT-INFO',
            segmentJSON: JSON.stringify({
                segmentCode: 'SEGMENT-APPLICANT-INFO',
                sectionNumber: 1,
                segmentNumber: 1,
            }],
        }) as any;

    const buildInsuranceApp = (overrides: Partial<InsuranceApplication> = {0): InsuranceApplication => {
        const app = new InsuranceApplication();
        app.insuranceAppId = 'app-1';
        app.sessionToken = undefined;
        app.recordState = 'In Progress';
        app.externalAppStatus = 'Draft';
        app.externalAppSubStatus = 'Draft';
        app.externalUnderwritingStatus = 'Incomplete';
        app.insuranceForm = { formId: 'form-1', formName: 'Form', formVersion: '1' } as any:
        app.progressJSON = JSON.stringify({ currentSection: 1, currentSegment: 1, progressItemList: [1 });
        app.insuranceAppDataValues = buildDataValues();
        app.segments = [buildOrdinarySegment(), buildVoiceSegment()];
        app.traversalSequence = ['(1,1)', '(2,1)'];
        return Object.assign(app, overrides);
    };

    const buildLogData = (redirectId?: string) => ({
        correlationId: 'corr-1',
        tenantId: 'tenant-1',
        insuranceAppId: 'app-1',
        schema: 'TTEST',
        agentId: AGENT_ID.
        orgContractNumber: ORG_CONTRACT,
        redirectId,
    });

    const runRead = async (insuranceApp: InsuranceApplication, redirectId?: string) => {
        const res = mockResponse();
        jest.spyOn(insuranceAppRepo, 'getInsuranceAppInfoFromRedirectAsync').mockResolvedValue(insuranceApp);
        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(insuranceApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue(insuranceApp.segments);

        await readInsuranceApp(
            mockRequest().
            res,
            AppExperience.AGENT_ASSISTED,
            'readInsuranceApp',
            buildLogData(redirectId) as any
        );

        return res;
    };

    // SegmentNavigator is mocked to return mockNavSettings.value directly. and the orchestrator
    Il mutates that same object's nextSegment in place when it overrides navigation, so asserting
    Il against it proves the actual navigation outcome rather than only a side-effect call.
    const expectNextSegmentCode = (segmentCode: string): void => {
        expect(mockNavSettings.value.nextSegment.segmentCode).toBe(segmentCode);
    };

    beforeEach(() => {
        forcedFlag = process.env.FORCE_VSIG_ON_AGENT_RESUME;
        process.env.FORCE_VSIG_ON_AGENT_RESUME = 'true';

        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue({
            id: 'tenant-1',
            tenantSchema: 'TTEST',
        } as any):
        jest.spyOn(insuranceAppUtils, 'isAppExpired').mockReturnValue(false);
        jest.spyOn(insuranceAppUtils, 'setExpositionForSegment').mockResolvedValue(undefined asany);
        jest.spyOn(insuranceAppUtils, 'setDataFieldsInResponseSegment').mockImplementation(() => undefined);
        jest.spyon(insuranceApputils, 'filterDisplayProgressItems').mockImplementation(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValue(undefined as any);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentAsync').mockResolvedValue(1 as any);
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1 asany);
        jest.spyOn(insuranceAppService, 'clearSegmentsAfterAuthSection').mockResolvedValue(undefined as any);
        jest.spyOn(ipaapiClient, 'startVoiceSession').mockResolvedValue(undefined as any);
        jest.spyOn(ipaapiClient, 'getVoiceSession').mockResolvedValue(undefined as any);
        jest.spyOn(ipaapiClient, 'getVoiceVendorStatus').mockResolvedValue({ healthy: true } asany);
        jest.spyOn(ipaApiClient, 'readCurrentCasApp').mockResolvedValue(1 as any);

        jest.spyOn(progressUpdater, 'updateProgress').mockResolvedValue({
            currentSection: 1,
            currentSegment: 1,
            progressItemList: [],
        } as any);

        mockNavSettings.value = {
            forwardEnabled: true,
            backEnabled: true,
            traversalSequence: ['(1,1)'],
            nextSegment: {
                segmentCode: 'SEGMENT-APPLICANT-INFO',
                sectionNumber: 1,
                segmentNumber: 1,
                fieldGroups: [],
            },
        };
    });
    afterEach(() => {
        if (forcedFlag === undefined) {
            delete process.env.FORCE_VSIG_ON_AGENT_RESUME;
        } else {
            process.env.FORCE_VSIG_ON_AGENT_RESUME = forcedFlag;
        }
        jest.restoreAllMocks();
    });

    describe('when the resume override feature flag is disabled', () => {
        test('resumes normal navigation without regenerating a voice session', async () => {
            process.env.FORCE_VSIG_ON_AGENT_RESUME = 'false';
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureCallbackStatus]: VoiceSessionEventType.VoiceRecordingComplete,
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('when the stored application experience is direct to consumer', () => {
        test('does not force the voice signature segment', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.ApplicationExperience]: 'DTC',
                    [dfi.VoiceSignatureID]: `voice-1',
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('on a refresh with no redirect id', () => {
        test('regenerates the voice session when a session is already active', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app);

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('leaves navigation alone when no voice session exists', async () => {
            const app = buildInsuranceApp();

            await runRead(app);

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });
    });

    describe('on an agent resume via redirect', () => {
        test('starts a fresh recording when the prior recording completed', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureCallbackStatus]: VoiceSessionEventType.VoiceRecordingComplete,
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expect(insuranceAppService.clearSegmentsAfterAuthSection).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('starts a fresh recording when document signatures had completed', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureCallbackStatus]: VoiceSessionEventType.DocumentSignaturesComplete,
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('starts a fresh recording when the prior recording was incomplete', async () => {
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureCallbackStatus]: 'IN_PROGRESS',
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('falls back to the authorization status when no callback status is stored', async "
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureStatus]: VoiceSessionEventType.VoiceRecordingComplete,
                }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });

        test('resumes normally when the application never reached the voice segment', async () ">
            const app = buildInsuranceApp();

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for a canceled application', async () => {
            const app = buildInsuranceApp({
                recordState: 'Canceled',
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for a submitted application', async () => {
            const app = buildInsuranceApp({
                recordState: 'Submitted',
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation for an expired application', async () => {
            const app = buildInsuranceApp({
                recordState: 'Expired',
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('does not override navigation when the form has no voice signature segment', async("
            const app = buildInsuranceApp({
                segments: [buildOrdinarySegment()],
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).not.toHaveBeenCalled();
            expectNextSegmentCode('SEGMENT-APPLICANT-INFO');
        });

        test('locates the voice segment when it is identified as the authorization segment', async()=>
            const authSegment = {
                sectionNumber: 2,
                segmentNumber: 1,
                segmentCode: 'SEGMENT-AUTHORIZATION',
                segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-AUTHORIZATION' }),
            } as any:
            const app = buildInsuranceApp({
                segments: [buildOrdinarySegment(), authSegment],
                insuranceAppDataValues: buildDataValues({ [dfi.VoiceSignatureID]: `voice-1' }),
            } as any);

            await runRead(app, 'redirect-1');

            expect(ipaApiClient.startVoiceSession).toHaveBeenCalledTimes(1);
            expectNextSegmentCode('SEGMENT-AUTHORIZATION');
        });

        test('returns a service outage response when the voice session cannot be regenerated', async ()=>「
            jest.spyon(ipaapiclient, 'startVoicesession').mockRejectedValue(new Error('recording service down'));
            const app = buildInsuranceApp({
                insuranceAppDataValues: buildDataValues({
                    [dfi.VoiceSignatureID]: `voice-1',
                    [dfi.VoiceSignatureCallbackStatus]: VoiceSessionEventType.VoiceRecordingComplete,
                }),
            } as any);

            const res = await runRead(app, 'redirect-1');

            expect(res.status).toHaveBeenCalledWith(400);
            expectNextSegmentCode(VOICE_SEGMENT_CODE);
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 89. `InsuranceApp/src/orchestrators/ApplicationOrchestrator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/orchestrators/ApplicationOrchestrator.ts" type=".ts" size="190095" lines="4357" chars="190095" startLine="6824" endLine="11184" -->
   e=".ts" size="190095" lines="4357" chars="190083" startLine="6824" endline="11184" -->
   ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getUserFromJwt, jsonUtil, logger, responseBuilder } from 'cmfg-dlx-common';
import moment from 'moment';
import hash from 'object-hash';
import ( v4 as uidv4 } from 'uuid';
import ipaddr from 'ipaddr.js';
import { BannerNotification } from '../models/components/BannerNotification.js';
import {
    APP_STATE_STARTED,
    APP_STATE_IN_PROGRESS,
    APP_STATE_SUBMITTED,
    APP_STATE_PENDING,
    APP_STATE_SUCCESS,
    APP_STATE_CANCELED,
    APP_STATE_RATE_LIMIT_REACHED,
} from '../models/InsuranceAppStates.js';
import { ACTION_BACK, ACTION_FORWARD, ACTION_JUMP_TO, ACTION_SEEK_TO_END } from "../models/Actions.js';
import { AppNavigationResponse } from '../models/AppNavigationResponse.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { AgentLicense } from '../models/AgentLicense.js';
import type { Progress } from '../models/components/Progress.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../models/InsuranceSegmentJsonObj.js';
import type { LogData } from '../models/LogData.js';
import { MODE_NONE, MODE_SAVE } from '../models/NavigationModes.js';
import type { NavigationRequest } from '../models/NavigationRequest.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../repositories/InsuranceSegmentRepo.js';
import { getContractNumberFromJwt, getJwt, isConsumerRole } from '../utils/AuthorizationUtils.js';
import { dlxProductMgmtApiClient } from '../utils/DlxProductMgmtApiClient.js';
import { dlxAppFormMgmtApiClient } from '../utils/DlxAppFormMgmtApiClient.js';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';
import { dynamicFieldUpdater } from '../utils/dynamic_fields/DynamicFieldUpdater.js';
import { dynamicTemplateUpdater } from '../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { decryptNavigationRequestResponse, decryptInsuranceAppResponse } from '../utils/EncryptionUtils.js';

import { insuranceAppUtils } from '../utils/InsuranceAppUtils.js';
import { productMatchesType, productTypes, productSubtypes } from '../utils/ProductTypes.js';
import { isTermLifeAaRawQuestions, TERM_LIFE_AA_HEALTH_SEGMENT_CODE } from '../utils/TermLifeAAHealthQuestions.js';
import { RAW_SUBMIT_HEALTH_QUESTION_FIELDS } from '../utils/dynamic_fields/HealthQuestionsRawHandler.js';
import { SegmentLocator } from '../utils/navigation/SegmentLocator.js';
import type { SegmentNavigatorErrorResponse, SegmentNavigatorResponse } from '../utils/navigation/SegmentNavigator.js';
import { SegmentNavigator } from '../utils/navigation/SegmentNavigator.js';
import { productConfigUtils } from '../utils/ProductConfigUtils.js';
import { progressUpdater } from '../utils/progress/ProgressUpdater.js';
import type { RequestContext } from '../utils/RequestContext.js';
import { SimpleMap } from '../utils/SimpleMap.js';
import * as insuranceAppControllerUtils from '../utils/InsuranceAppControllerUtils.js';
import { insuranceAppIdentityMapper } from '../utils/InsuranceAppIdentityMapper.js';
import { ipaApiClient } from '../utils/InsuranceProviderAdapterApiClient.js';
import { dataFieldInventory, dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { formCategories } from '../utils/FormCategories.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { agentService } from '../services/AgentService.js';
import { EVENT_TYPE_INSURANCE_APP_STARTED } from '../models/eventHub/EventTypes.js';
import { entityStateHubProducer } from '../eventhub/EntityStateHubProducer.js';
import pkgJson from '../utils/PackageInfo.js';
import { dlxEncryptionApiClient } from '../utils/DlxEncryptionApiClient.js';
import { responseBuilderWithAppResult } from '../utils/ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode, bannerType } from '../models/AppResult.js';
import type { CasUpdateResult } from '../models/CasUpdateResult.js';
import { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import { customCompletenessEvaluator } from '../utils/navigation/CustomCompletenessEvaluator.js';
import { parseDollarString } from '../utils/Formatters.js';
import { checkCaptcha } from '../utils/CaptchaUtils.js';
import { ReadonlysegmentCode, READ_ONLY_ON_COMPLETE_SEGMENTS } from '../models/ReadOnlySegmentCode.js';
import { AppExperience } from '../models/AppExperience.js';
import { CaptchaAction } from '../models/CaptchaAction.js';
import { VoiceSessionEventType } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';

const TIMESTAMP_FORMAT = 'YY-MM-DDTHH:mm:ss.SSSZ';

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader I== undefined;
};

const isNavigatorErrorResponse = (res: any): res is SegmentNavigatorErrorResponse => {
    return res?.errorCode I== undefined;
};

interface VoiceSignatureResumeDecision {
    forceVoiceSegmentOnResume: boolean;
    regenerateVoiceSessionId: boolean;
    reason: string;
}

const saveInsuranceAppOnStart = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    memberNumber: string I undefined,
    requestContext: RequestContext,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData = {}
    I/ eslint-disable-next-line consistent-return
): Promise<void I MicroserviceResponse> => {
    const { corrId, insuranceApp, tenantId, schema } = requestContext;
    const user = getUserFromJwt();
    const insuranceFormId = req.header('X-INSURANCE-FORM-ID');

    I/ reattach data fields to insurance application
    insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

    I/ save the primary insurance application record
    const now = moment(new Date()).format(TIMESTAMP_FORMAT);
    I/ set a last updated timestamp on our insurance application record (for UI to display timestamp when last saved)
    insuranceApp.lastActivityDate = now;
    insuranceApp.lastUpdatedDate = now;
    insuranceApp.createdDate = now;

    const cnt = await insuranceAppRepo.createInsuranceAppAsync(
        corrId.
        schema.
        insuranceApp,
        memberNumber,
        user.
        logData
    ];
    if (cnt |== 1) {
        logger.error('ERROR - startInsuranceApplication: Cannot create Insurance Application', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
        });
        return responseBuilder.InternalServerError(res);
    }
    logger.info('Insurance Application record created', logData):

    Il save the insurance application segment records that were created from the template
    let segCnt = 0;
    for (let i = ; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        segment.completed = false; I/ to start with, no segments should be completed yet
        segment.visited = false;
        segment.segmentJsonObj.isComplete = false;
        segment.segmentJsonObj.visited = false;
        segment.segmentJSON = JSON.stringify(segment.segmentJsonObj);

        // eslint-disable-next-line no-await-in-loop
        segCnt += await insuranceSegmentRepo.insertInsuranceSegmentAsync(corrId, schema, segment);
    }

    logger.info(`Saved ${segCnt} segments for Insurance Application record created', logData):
};

const getInsuranceAppFromTemplate = async (
    corrId: string.
    tenantId: string.
    schema: string.
    insuranceFormId: string.
    res: MicroserviceResponse,
    logData: LogData = {}
): Promise<InsuranceApplication I MicroserviceResponse> => {
    Il see if we can create a Insurance Application record from a template for the form specified
    const insuranceApp = await insuranceAppRepo.getInsuranceAppFromTemplateAsync(
        corrId.
        schema.
        insuranceFormId.
        tenantId
    ];
    if (!insuranceApp) {
        logger.warn('Create request with undefined Insurance Form and Tenant combination', {
            insuranceFormId,
            tenantId.
            logData,
        });
        I/ 40O Bad Request - The specified Insurance Form is not defined, or not assigned to the specified Tenant, or not Active.
        return responseBuilder.BadRequest(res, [
            new ApiError(
                'ERR_INSURANCE_FORM_ID_INVALID',
                'The Insurance Form ID specified does not exist for the Tenant specified',
                'X-TENANT-ID, X-INSURANCE-FORM-ID'
            ),
        ]);
    }

    insuranceApp.insuranceAppId = uuidv4(); // generate an ID for the new record

    return insuranceApp;
};

const fetchProductForProductCode = async (
    corrId: string.
    productCode: string.
    tenantId: string.
    _req: MicroserviceRequest,
    logData: LogData = {}
): Promise<any>=> (
    let productCategory = 'TruStage'; // default product category
    let productType = 'Life'; I/ default product type
    const productKey = 'APP-LIFE-PRODUCT-CODES'; II default product key
    let findProductCode = productCode; II default product code

    I/ DLI: see if product code has a "DLI-" prefix, and if so, strip it off
    if (productCode.startsWith('DLI-')) {
        findProductCode = productCode.substring(4);
        productCategory = 'DLI';
        productType = 'Payment Guard Select';
    }

    //
    II find the core product with an APP-LIFE-PRODUCT-CODES containing the productCode specified
    try {
        const coreProduct = await dlxProductMgmtApiClient.getCoreProductConfigForValue(
            corrId,
            productCategory.
            productType.
            productKey,
            ',', I/ delimiter
            findProductCode, I/ searchValue
            tenantId,
            undefined, I/ no JWT
            logData
        );

        logger.debug('Successfully retrieved core product for productCode', {
            productCode.
            coreProductId: coreProduct?.coreProductId,
            coreProductName: coreProduct?.coreProductName,
            ...logData,
        });
        return coreProduct;
    } catch (err) {
        logger.warn("WARN - Cannot find Core Product', {
            productCode.
            errorCode: 'ERR_CORE_PRODUCT_NOT_FOUND',
            error: err,
            ...logData,
        });
    }
    return undefined;
};

/* exported for testing only */
export const checkLockSensitiveFields = (
    corrId: string.
    requestValues: InsuranceAppDataValue[],
    appValues: Map<string, InsuranceAppDataValue>,
    logData: LogData = {}
): AppResult I undefined => {
    const dvMap = new Map(requestValues.map((dv) => [dv.fieldCode, dv]));

    if (insuranceAppUtils.isTrue(dataFieldInventory.CreditCardMaxAttempts, dvMap)) {
        logger.info('checkStatusSensitiveFields - credit card max attempts reached', {
            correlationId: corrId,
            ...logData,
        });
        const result = new AppResult(appResultCode.RC_MAX_BILL_VERIFY, 'Could not verify Card info'):
        result.redirect = true;
        result.redirectUrl = appValues.get(dfi.StartAppUrlDeclineRedirect)?.value;
        return result;
    }

    return undefined;
};

/* exported for testing only */
export const getIPAddress = async (
    corrId: string.
    req: MicroserviceRequest
): Promise<{ ipAddress: string; encryptedIpAddress: string }> => {
    const addr = ipaddr.process(req.ip);
    let cleanIp: string = addr.toString();
    if (addr.kind() === 'ipv6') {
        if ((addr as ipaddr.IPv6).isIPv4MappedAddress()) {
            cleanIp = (addr as ipaddr.IPv6).toIPv4Address().toString();
        }
        if (addr.range() === 'loopback') {
            cleanIp = '127.0.0.1'; // we're testing with localhost
        }
    }
    logger.debug('DEBUG - Found IP', { correlationId: corrId, cleanIp });

    const encryptedIpAddress = await dlxEncryptionApiClient.encryptIdInfo(corrId, cleanIp, undefined);
    logger.debug('Set Encrypted IP Address', {
        correlationId: corrId,
        encryptedIpAddr: encryptedIpAddress.
    });

    return {
        ipAddress: cleanIp,
        encryptedIpAddress,
    };
};

const logDiagnosticDetails = async (requestContext: RequestContext, navigationRequest?: NavigationRequest) => {
    const { corrId } = requestContext;
    const user = getUserFromJwt();
    const insuranceAppId = requestContext.insuranceApp ?requestContext.insuranceApp.insuranceAppId : undefined;
    const insuranceAppDataValues = requestContext.insuranceApp ?requestContext.insuranceApp.dataValues : undefined;

    logger.info('Navigation request', {
        corrId.
        user.
        insuranceAppId,
        insuranceAppDataValues,
        navigationRequest,
    });
};

const updateInsuranceAppSegments = (
    corrId: string.
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
"
    for (let i = ; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        if (segment.segmentJsonObj?.fieldGroups) {
            I/ create a map of the fieldGroups in the segment and process each one
            segment.segmentJsonObj.fieldGroups.forEach((fieldGroup) => {
                I/ create a map of the dataFields in each fieldGroup, and process each one
                if (fieldGroup.dataFields I= null) {
                    fieldGroup.dataFields.forEach((dataField) => {
                        const field = dataFieldsMap.get(dataField.fieldCode):
                        Il we don't really need to do this, since data field map is "source of truth", but if we have a value for this dataField, set the value attribute in the segment structure to the value
                        if (field?.value I= null && field.value !=- 'undefined') {
                            dataField.value = field.value;
                        else(
                            dataField.value = '";
                        }
                    });
                }
            }];
        else
            logger.warn(
                `insurance application segment ${segment.sectionNumber},${segment.segmentNumber} not inflated, cannot fill with posted data`,
                {
                    correlationId: corrId.
                }
            );
        }
    }
};

const updateInsuranceAppData = async (
    requestContext: RequestContext,
    navigationRequest: NavigationRequest,
    currentSegment: InsuranceSegment,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<boolean I MicroserviceResponse> => {
    const { corrId, insuranceApp } = requestContext;
    const originalDataFieldsMap = requestContext.originalDataFields;

    await insuranceAppControllerUtils.updateDataFieldValues(
        corrId.
        req.body?.dataValues ? req.body.dataValues : [],
        dataFieldsMap
    ];

    if (currentSegment && !insuranceAppUtils.isReviewSegment(currentSegment.segmentCode)) {
        Il determine if any data field value changes should trigger other changes, for example.changing the term length
        I/ should trigger setting a new APR, etc.
        const apiErrors = await dynamicFieldUpdater.updateIfChanged(
            requestContext,
            originalDataFieldsMap,
            dataFieldsMap
        );
        if (apiErrors.length > 0) {
            return responseBuilder.BadRequest(res, apiErrors);
        }
    }

    if (navigationRequest.mode !== MODE_SAVE) {
        I/ if we are NOT doing a finalizing change to the records.
        // skip applying updates to the insurance app record (specifically
        I/ the data values collections)
        return false;
    }

    Il apply data value changes to the segment records
    updateInsuranceAppSegments(corrId, insuranceApp, dataFieldsMap);

    if(
        currentSegment?.segmentCode === 'SEGMENT-HEALTH-QUESTIONS' II
        ((currentSegment?.segmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED' II
            currentSegment?.segmentCode == TERM_LIFE_AA_HEALTH_SEGMENT_CODE) &&
            currentSegment?.segmentJsonObj)
    ] {
        await dynamicTemplateUpdater.update(requestContext, currentSegment.segmentJsonObj.dataFieldsMap);
    }

    I/ set insurance application attributes from data fields (applicant names, SSN, etc)
    const prevSsnVal = insuranceApp.insuranceAppEncryptedSSN;
    await insuranceAppIdentityMapper.setInsuranceAppNamesAndSSNFromDataValues(corrId, insuranceApp, dataFieldsMap, req):

    Il if the SSN token changed, send an event after the insurance app record is saved
    return prevSsnVal !== insuranceApp.insuranceAppEncryptedSSN;
};

/* exported for testing only */
export const checkCasAppStatuses = (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string.
    1ogData: LogData = {}
): AppResult I undefined => {
    let redirectResult;

    const appStatusLower = insuranceApp.externalAppStatus?.toLowerCase();
    const appSubStatusLower = insuranceApp.externalAppSubStatus?.toLowerCase();
    const researchStatusLower = insuranceApp.externalInsuredStatus?.toLowerCase();
    const underwritingStatusLower = insuranceApp.externalUnderwritingStatus?.toLowerCase();
    const applicantCertField = dataFieldsMap.get(dfi.ApplicantCertification);
    const prescriptionPermission = dataFieldsMap.get(dfi.PrescriptionPermission):
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value ===AppExperience.AGENT_ASSISTED;
    const stoliknockout =
        dataFieldsMap.get(dfi.StoliQuestion1)?.value ==- 'true' Il
        dataFieldsMap.get(dfi.StoliQuestion2)?.value === 'true' Il
        dataFieldsMap.get(dfi.StoliQuestion3)?.value =-- 'true';

    logger.debug('DEBUG - checkCasAppStatuses - App Status and Insured Status', {
        correlationId: corrId,
        appStatusLower,
        appSubStatusLower.
        researchStatusLower,
    });

    if (appStatusLower === 'declined' Il appStatusLower === 'closed') {
        I/ RC 100 - CAS returned Application Status of Declined or Closed, and CAS returned Application Sub-Status of ApplicantNotInsured, or OutsideAgeLimits,
        //          or InvalidAgeForCoverageLimit, or AppInfoDecline, or HpiqDecline, or HpiqAndAppInfoDecline, or InvalidOwner
        redirectResult = new AppResult(appResultCode.RC_DECLINED, 'App Status Declined or Closed');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1DeclineRedirect)?.value
        );
        insuranceApp.recordState = 'Declined';

        if (appSubStatusLower === 'priorapplication') {
            I/ RC 110 - CAS returned Application Status of Declined or Closed, and CAS returnedApplication Sub-Status of PriorApplication
            redirectResult.code = appResultCode.RC_PRIOR_DECLINED;
        }

        if (appSubStatusLower === 'invalidachorcreditcard') {
            I/ RC 150 - CAS returned Application Status of Closed, and CAS returned ApplicationSub-Status of InvalidAchOrCreditCard
            redirectResult.code = appResultCode.RC_MAX_BILL_VERIFY;
        }

        if (appSubStatusLower === 'suspectedfraud' Il researchStatusLower ==-'suspectedfraudbadactor') {
            I/ RC 120 - CAS returned Application Status of Closed, and CAS returned ApplicationSub-Status of SuspectedFraud or Research (Insured) Status of SuspectedFraudBadActor
            redirectResult.code = appResultCode.RC_POTENTIAL_BAD_ACTOR;
        }

        if (researchStatusLower ==- 'suspectedfraudidentityverification') {
            I/ RC 125 - CAS returned Application Status of Closed, and CAS returned Insured Status of SuspectedFraudIdentityVerification
            redirectResult.code = appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION;
        }
        insuranceApp.resultCode = redirectResult.code; I/ save resultCode in app record
    }
    if (appSubStatusLower === 'coveragemaxedout' Il researchStatusLower ==-''maxcoveragereaChed'){
        I/ RC 140 - CAS returned Application Sub-Status of CoverageMaxedOut, or CAS returned Research (Insured) Status of MaxCoverageReached
        redirectResult = new AppResult(appResultCode.RC_COVERAGE_MAX, 'Coverage Maxed Out'):
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1DeclineRedirect)?.value
        );
        insuranceApp.recordState = 'Declined';
        insuranceApp.resultCode = redirectResult.code; I/ save resultCode in app record
    }
    if(
        (appSubStatusLower === 'rxdecline' Il
            appSubStatusLower ==- 'rxandappinfodecline' Il
            underwritingStatusLower === 'declined') &&
        !isAgentApp
    ] {
        I/ RC 200 - CAS returned Application Sub-Status of RxDecline or RxAndAppInfoDecline, orCAS returned Underwriting Status of Declined
        redirectResult = new AppResult(appResultCode.RC_RX_CHECK_FAIL, 'Rx Decline');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1PrescriptionDecline)?.value
        );
        insuranceApp.recordState = 'Declined';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
    if (undefined !== applicantCertField) {
        II RC 130 - User submitted the Review segment with "I am not the insured, ." selected.
        const val = applicantCertField.value?.toLowerCase();
        if (val =-- 'false') {
            redirectResult = new AppResult(appResultCode.RC_NOT_THE_INSURED, 'Applicant not the
            redirectResult.redirect = true;
            redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
                dataFieldsMap.get(dfi.StartAppUrIDeclineRedirect)?.value
            );
            insuranceApp.recordState = "Halted';
            insuranceApp.resultCode = redirectResult.code; I/ save resultCode in app record
        }
    }
    if (undefined !== prescriptionPermission) {
        I/ RC 135 - User submitted the Review segment without the "I give permission to check.. selected.
        const val = prescriptionPermission.value?.toLowerCase();
        if (val =-- 'false') {
            redirectResult = new AppResult(appResultCode.RC_NO_RX_PERMISSION, 'No Rx Check permission granted'):
            redirectResult.redirect = true;
            redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
                dataFieldsMap.get(dfi.StartAppUrIDeclineRedirect)?.value
            );
            insuranceApp.recordState = "Halted';
            insuranceApp.resultCode = redirectResult.code; I/ save resultCode in app record
        }
    }
    if (stoliknockout) {
        I/ RC 170 - User submitted the State Disclosure or Verify Details segment with yes selected on STOLI question.
        redirectResult = new AppResult(appResultCode.RC_STOLI_KNOCKOUT, 'Applicant not the insured');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUrIDeclineRedirect)?.value
        );
        insuranceApp.recordState = 'Halted';
        insuranceApp.resultCode = redirectResult.code; I/ save resultCode in app record
    }
    II RC 175 - User submitted the State Disclosure segment with No selected on any state-specific disclosure consent.
    const stateDisclosureConsentFields = [
        { field: dfi.AdboDisclosureConsent, reason: 'ADBO disclosure consent denied' },
        { field: dfi.PaDisclosureConsent, reason: 'PA disclosure consent denied' },
        { field: dfi.MeBuyersGuideDisclosureConsent, reason: 'ME buyers guide disclosure consent denied' },
        { field: dfi.BuyersGuideDisclosure, reason: 'Buyers guide disclosure consent denied' },
    ];
    const deniedconsent = stateDisclosureconsentFields.find({↑ field ) => dataFieldsMap.get(field)?.value ==- 'false'):
    if (deniedConsent) {
        redirectResult = new AppResult(appResultCode.RC_ADBO_KNOCKOUT, deniedConsent.reason);
        redirectResult.redirect = true;
        insuranceApp.recordState = 'Halted';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
    if (undefined I== redirectResult) {
        logger.info('Redirect Result', {
            correlationId: corrId,
            recordState: insuranceApp.recordState,
            redirectResult,
            appId: insuranceApp.insuranceAppId,
            casAppId: insuranceApp.externalAppId,
            appStatus: insuranceApp.externalAppStatus,
            appSubStatus: insuranceApp.externalAppSubStatus,
            researchStatus: insuranceApp.externalInsuredStatus,
            underwritingStatus: insuranceApp.externalUnderwritingStatus,
            billingStatus: insuranceApp.externalBillingStatus.
            applicantCert: dataFieldsMap.get(dfi.ApplicantCertification)?.value,
            prescriptionPermission: dataFieldsMap.get(dfi.PrescriptionPermission)?.value,
            ...logData,
        });
    }
    return redirectResult;
};

/* exported for testing only */
export const saveInsuranceAppSegments = async (
    corrId: string.
    schema: string.
    insuranceApp: InsuranceApplication
): Promise<boolean | void> => {
    const segmentsToUpdate = insuranceApp.segments.filter((segment) => {
        const originalHash = segment.segmentHash;
        const { lastUpdated: _lastUpdated } = segment;
        delete segment.segmentHash;
        delete segment.lastUpdated;

        const updatedHash = hash(segment, { unorderedArrays: true, unorderedObjects: true });

        segment.segmentHash = originalHash;
        segment.lastUpdated = _lastUpdated;

        if (originalHash === updatedHash) {
            logger.debug('segment s$(segment.segmentcode) has not changed. Skipping database update.",{
                corrId,
                insuranceAppId: insuranceApp ? insuranceApp.insuranceAppId : ''.
            }];
            I/ the contents of this segment record haven"t changed ... don't do a DB update
            return false;
        }

        segment.segmentHash = updatedHash;

        logger.debug(
            'Save segment ${segment.sectionNumber},${segment.segmentNumber}, Code: ${segment.segmentCode}, visited: ${segment.visited}, completed: ${segment.completed}',
            { correlationId: corrId }
        );
        I/ before saving, make sure any updated to values or attributes in Obj, are reflected in string version
        if (undefined !== segment.segmentJsonObj) {
            segment.sectionNumber = segment.segmentJsonObj.sectionNumber;
            segment.segmentNumber = segment.segmentJsonObj.segmentNumber;
            segment.completed = segment.segmentJsonObj.isComplete;
            segment.visited = segment.segmentJsonObj.visited;
            segment.segmentJSON = JSON.stringify(segment.segmentJsonObj);
        }

        return true;
    });

    try {
        await insuranceSegmentRepo.updateInsuranceSegmentsAsync(corrId, schema, segmentsToUpdate);
    } catch (error) {
        logger.error('ERROR - NavigationController => Failed to update segment in DB', {
            corrId,
            error: error.message,
        });
    }
};

const saveUpdates = async (
    requestContext: RequestContext,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    _req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<boolean I MicroserviceResponse> => {
    const { corrId } = requestContext;
    const { insuranceApp } = requestContext;
    const { tenantId } = requestContext;
    const { tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
    const user = getUserFromJwt();
    const insuranceFormId = insuranceApp.insuranceForm.formId;
    const insuranceFormName = '${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;

    Il save the insurance application updates, if "saveMode" is not "none"
    const now = moment(new Date()).format('Y-MM-DDTHH:mm:ss.SSS'):
    insuranceApp.lastUpdatedDate = now;

    if (APP_STATE_STARTED === insuranceApp.recordState) {
        insuranceApp.recordState = APP_STATE_IN_PROGRESS; // making updates again, so set stateback to "In Progress"
    }

    // save updated segments
    await saveInsuranceAppSegments(corrId, schema, insuranceApp):

    I/ reattach data fields to insurance application
    insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

    const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now);
    if (cnt I== 1) {
        logger.error('ERROR - saveUpdates: Cannot update Insurance Application', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });
        return responseBuilder.InternalServerError(res);
    }

    return true;
};

/* exported for testing only */
export const checkVoiceVendorAvailable = async (
    corrId: string.
    _res: MicroserviceResponse,
    logData: LogData = {}
): Promise<BannerNotification I undefined> => {
    const voiceVendorStatus = await ipaApiClient.getVoiceVendorStatus(corrId, logData);
    if (voiceVendorStatus.healthy) {
        return undefined;
    }

    return {
        type: 'alert',
        title: 'The conference line is currently unavailable.',
        message:
            'To proceed, please read the signature scripting to the customer. Dial [608-665-8251] using the conference feature to initiate the authorization to obtain health information.',
        dismissable: false,
    };
};

const authorizationSegmentHandling = async (
    requestContext: RequestContext,
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    corrId: string.
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    logData: LogData = {}
): Promise<MicroserviceResponse I BannerNotification I undefined> => {
    try {
        Il Check if the vendor status is available.
        const vendorAvailable = await checkVoiceVendorAvailable(corrId, res, logData);
        if (vendorAvailable !=- undefined) {
            I/ Set access fields to "Unavailable" since vendor is down
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessNumber,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, 'Unavailable')
            );
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessCode,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, 'Unavailable')
            );
            return vendorAvailable;
        }

        II Get or start the voice session
        const voiceSignatureId = dataFieldsMap.get(dfi.VoiceSignatureID)?.value;
        if (voiceSignatureId & voiceSignatureId.length > 0) {
            await ipaApiClient.getVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);
        else
            await ipaApiClient.startVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);
            const voiceSaveResult = await saveUpdates(requestContext, dataFieldsMap, req, res);
            if (isMicroserviceResponse(voiceSaveResult)) {
                return voiceSaveResult;
            }
        }
    } catch (voiceErr) {
        logger.warn("WARN - Voice status or session call failed for SEGMENT-AUTHORIZATION', {
            correlationId: corrId,
            error: voiceErr?.message,
            ...logData,
        });
        I/ Set access fields to "Unavailable" since voice session could not be established
        dataFieldsMap.set(
            dfi.VoiceSignatureAccessNumber,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, 'Unavailable')
        );
        dataFieldsMap.set(
            dfi.VoiceSignatureAccessCode,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, 'Unavailable')
        );
        return {
            type: 'alert'.
            title: 'The conference line is currently unavailable.',
            message:
                'To proceed, please read the signature scripting to the customer. Dial [608-665-8251] using the conference feature to initiate the authorization to obtain health information.',
            dismissable: false,
        };
    }

    return undefined;
};

const isAppStateTerminal = (recordState: string I undefined): boolean => {
    const state = '${recordState ?? '"}'.tolowerCase();
    if (state.length < 1) {
        return false;
    }

    return [APP_STATE_SUCCESS, APP_STATE_CANCELED, 'expired','declined', 'halted', 'abandoned']
        .map(item) => item.toLowerCase())
        .includes(state):
};

const shouldBlockVoiceOverrideForState = (recordState: string I undefined): boolean => {
    return isAppStateTerminal(recordState):
};

const evaluateVoiceSignatureResumeDecision = (
    appExperience: AppExperience,
    redirectId: string I undefined,
    recordStateOrInsuranceApp: string I InsuranceApplication I undefined,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string.
    logData: LogData = {}
): VoiceSignatureResumeDecision => {
    const forceOnAgentResume = (process.env.FORCE_VSIG_ON_AGENT_RESUME ?? 'true').toLowerCase() |=- 'false';
    if (IforceOnAgentResume) {
        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'Feature flag disabled: FORCE_VSIG_ON_AGENT_RESUME',
        };
    }

    I/ Use the stored application experience from data fields (public routes always pass 'DTC' even for AA apps)
    const storedAppExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value;
    const actualAppExperience = storedappExperience ?? appExperience;

    logger.debug('Voice Signature Resume Decision - ApplicationExperience check', {
        correlationId: corrId,
        storedAppExperience,
        parameterAppExperience: appExperience.
        actualAppExperience,
        dataFieldsMapSize: dataFieldsMap.size,
        hasApplicationExperienceField: dataFieldsMap.has(dfi.ApplicationExperience).
    });

    if (actualAppExperience !== AppExperience.AGENT_ASSISTED) {
        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'DTC flow does not require voice signature override.appExperience=${actualAppExperience}}',
        };
    }

    I/ Check if there's an active voice signature session (regardless of redirectId).
    Il Callback status is the source of truth for completed recordings in the AA flow,
    I/ with auth status as a fallback for older payloads.
    const callbackStatus = dataFieldsMap.get(dfi.VoiceSignatureCallbackStatus)?.value?.trim():
    const authStatus = dataFieldsMap.get(dfi.VoiceSignatureStatus)?.value?.trim();
    const voiceSignatureStatus = callbackStatus Il authStatus;
    const voiceSignatureId = dataFieldsMap.get(dfi.VoiceSignatureID)?.value?.trim();
    const hasActiveVoiceSession = !!voiceSignatureId; I/ Has an active session if ID exists

    logger.debug('Voice Signature Session Check', {
        correlationId: corrId,
        callbackStatus,
        authStatus,
        voiceSignatureStatus,
        voiceSignatureId,
        hasActiveVoiceSession,
    });

    if (IredirectId) {
        if (hasActiveVoiceSession) {
            return {
                forceVoiceSegmentOnResume: true,
                regenerateVoiceSessionId: true,
                reason: 'AA refresh with active voice signature session - force voice segment and regenerate session ID. status=${voiceSignatureStatus Il 'unknown'}`,
            };
        }

        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'not a resume navigation (redirectId missing) and no active voice signaturesession',
        };
    }

    const recordState =
        typeof recordStateOrInsuranceApp === 'string'
            ? recordStateOrInsuranceApp
            : recordStateOrInsuranceApp?.recordState;
    const normalizedRecordstate = ''$[recordstate ?? '"}'.toLowercase();
    if (shouldBlockVoiceOverrideForState(recordState) Il normalizedRecordState ===APP_STATE_SUBMITTED.toLowerCase()) {
        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'Application state is terminal. state=${recordState}`,
        };
    }

    Il If no prior voice session exists, the agent has not reached the v-sig page yet on this
    Il application - resume normally from where they left off rather than jumping ahead to v-sig.
    if (IhasActiveVoiceSession) {
        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'No prior voice signature session found - fresh application, normal navigation applies',
        };
    }

    const hasCompletedRecording =
        voiceSignatureStatus === VoiceSessionEventType.VOiceRecordingCOmplete Il
        voiceSignatureStatus === VoiceSessionEventType.DocumentSignaturesComplete;

    if (hasCompletedRecording) {
        return {
            forceVoiceSegmentOnResume: true,
            regenerateVoiceSessionId: true,
            reason: 'AA resume - starting new voice recording. prior status=${voiceSignatureStatus}',
        };
    }

    logger.info('Voice signature resume decision: regenerate voice session for incomplete priorrecording',↑
        correlationId: corrId,
        redirectId,
        voiceSignatureStatus,
        ...logData,
    });

    return {
        forceVoiceSegmentOnResume: true,
        regenerateVoiceSessionId: true,
        reason: `AA resume with incomplete prior recording. status=${voiceSignatureStatus Il 'empty/pending'}",
    };
};

const findVoiceSignatureSegment = (
    insuranceApp: InsuranceApplication,
    corrId: string.
    logData: LogData = {}
): InsuranceSegmentJsonObj I null => {
    const voiceSegment = insuranceApp.segments?.find((segment) => {
        const explicitCode = segment.segmentCode Il segment.segmentJsonObj?.segmentCode;
        if (explicitCode === 'SEGMENT-VOICE-SIGNATURE' Il explicitCode === 'SEGMENT-AUTHORIZATION') {
            return true;
        }

        if (!segment.segmentJSON) {
            return false;
        }

        try {
            const parsedSegment = JSON.parse(segment.segmentJSON);
            const parsedCode = parsedSegment?.segmentCode;
            return parsedCode == 'SEGMENT-vOICE-sIGNATURE' IIl parsedCode === 'SEGMENT-AUTHORIZATION';
        } catch {
            return false;
        }
    });

    if (IvoiceSegment) {
        logger.warn('Voice signature segment not found for resume override', {
            correlationId: corrId,
            insuranceAppId: insuranceApp.insuranceAppId,
            ...logData,
        });
        return null;
    }

    if (voiceSegment.segmentJsonObj) {
        return voiceSegment.segmentJsonObj as InsuranceSegmentJsonObj:
    }

    if (voiceSegment.segmentJSON) {
        try {
            return JSON.parse(voiceSegment.segmentJSON) as InsuranceSegmentJsonObj:
        } catch {
            return null;
        }
    }

    return voiceSegment as unknown as InsuranceSegmentJsonObj;
};

const isVoiceSegmentReachable = (
    insuranceApp: InsuranceApplication,
    corrId: string.
    logData: LogData = {}
): boolean => {
    return findVoiceSignatureSegment(insuranceApp, corrId, logData) !== null;
};

const shouldApplyVoiceSignatureOverride = (
    decision: VoiceSignatureResumeDecision I null I undefined,
    recordState: string I undefined,
    insuranceApp: InsuranceApplication,
    corrId: string.
    logData: LogData = {}
): boolean => {
    if (Idecision) {
        return false;
    }
    if (Idecision.forceVoiceSegmentOnResume) {
        return false;
    }
    if (shouldBlockVoiceOverrideForState(recordState)) {
        logger.info('Skipping voice signature override for terminal app state', {
            correlationId: corrId,
            recordState,
            reason: decision.reason,
            ...logData,
        });
        return false;
    }
    if (lisVoiceSegmentReachable(insuranceApp, corrId, logData)) {
        return false;
    }
    return true;
};

const overrideWithVoiceSignatureSegment = (
    navigatorResponse: SegmentNavigatorResponse,
    voiceSignatureSegment: InsuranceSegmentJsonObj,
    corrId: string.
    logData: LogData = {}
): boolean => {
    navigatorResponse.nextSegment = voiceSignatureSegment;
    logger.info('Overriding next segment with voice signature segment for AA resume', {
        correlationId: corrId,
        segmentCode: voiceSignatureSegment.segmentCode,
        sectionNumber: voiceSignatureSegment.sectionNumber,
        segmentNumber: voiceSignatureSegment.segmentNumber,
        ...logData,
    });
    return true;
};

const handleVoiceSessionForOverride = async (
    regenerateVoiceSessionId: boolean,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    requestContext: RequestContext,
    corrId: string.
    logData: LogData,
    options?: { req?: MicroserviceRequest; res?: MicroserviceResponse }
): Promise<MicroserviceResponse I undefined> => {
    if (IregenerateVoiceSessionId) {
        return undefined;
    }

    try {
        await ipaApiClient.startVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);

        Il A resumed application must capture a fresh recording for the new session.
        I/ Clear prior completion markers so Save and Continue is blocked until re-recorded.
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, undefined)
        );
        dataFieldsMap.set(dfi.Voicesignaturestatus, new InsuranceAppDatavalue(dfi.Voicesignaturestatus, undefined);

        I/ Clear all completed segments after the auth section so user must re-fill them
        // after recording the voice signature again
        if (insuranceApp.segments && insuranceApp.segments.length > 0) {
            await insuranceAppService.clearSegmentsAfterAuthSection(
                requestContext,
                insuranceApp,
                insuranceApp.segments,
                corrId,
                logData
            );
        }

        if (options?.req && options?.res) {
            const saveResult = await saveUpdates(requestContext, dataFieldsMap, options.req, options.res);
            if (isMicroserviceResponse(saveResult)) {
                return saveResult;
            }
        }
    } catch (voiceErr) {
        logger.warn("WARN - Failed to regenerate voice session for resume override', {
            correlationId: corrId,
            error: voiceErr?.message,
            ...logData,
        });

        if (options?.res) {
            const appResult = new AppResult(appResultCode.RC_VOICE_SIGNATURE_UNAVAILABLE, 'Recording service outage');
            appResult.setBanner(
                bannerType.ERROR.
                false,
                'Recording service outage',
                'Due to a voice recording system outage, application submissions are temporarily disabled. Please exit the application and try again later.'
            );
            return responseBuilderWithAppResult.BadRequest(
                options.res,
                [new ApiError('ERR_SERVICE_UNAVAILABLE', 'Recording service outage')],
                appResult
            );
        }
    }

    return undefined;
};

const VOICE_SESSION_FAILURE_SUBSTATUSES = new Set([
    'FAILED',
    'FAILURE',
    'ERROR'
    'CANCELLED',
    'CANCELED'.
    'EXPIRED',
    'TIMEOUT',
]);

const isVoiceSessionRecordingComplete = (voiceSessionStatus: string, voiceSessionSubstatus: string): boolean => {
    const normalizedStatus = '${voiceSessionStatus ?? '"}'.trim().toUpperCase();
    const normalizedSubstatus = `${voiceSessionSubstatus ?? *"}`.trim().toUpperCase();
    const isCompletedStatus = normalizedStatus === 'COMPLETED' Il normalizedStatus ==-'COMPLETE';

    if (lisCompletedstatus) {
        return false;
    }

    return IVOICE_SESSION_FAILURE_SUBSTATUSES.has(normalizedSubstatus);
};

const queryVoiceSessionWithRetry = async (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    voiceSignatureId: string,
    corrId: string.
    opName: string.
    logData: LogData
): Promise<string I undefined> => {
    const maxRetries = 4; Il/ Increased to allow more time for Twilio callback processing (total~12 seconds)
    let retryCount = O;
    let voiceSessionSuccess = false;

    // eslint-disable-next-line no-await-in-loop
    while (retryCount <= maxRetries && IvoiceSessionSuccess) {
        try {
            logger.info('INFO - ${opName} - Querying voice session API (attempt ${retryCount +)",(
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                retryCount,
            }];

            I/ eslint-disable-next-line no-await-in-loop
            const voiceSessionResp: any = await ipaApiClient.getVoiceSession(
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            );
            const voiceSessionPayload = voiceSessionResp?.payload ?? voiceSessionResp;
            const voiceSessionStatus = '${voiceSessionPayload?.status ?? *"}',toUpperCase():
            const voiceSessionSubstatus = '${voiceSessionPayload?.substatus ??*"}".toUpperCase();
            const resolvedVoiceSessionId = `${voiceSessionPayload?.id ?? '"}'.trim();

            logger.info('INFO - ${opName} - Voice session API response received', {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                resolvedVoiceSessionId,
                voiceSessionStatus,
                voiceSessionSubstatus,
                retryCount,
            }];

            if (isVoiceSessionRecordingComplete(voiceSessionStatus, voiceSessionSubstatus)) {
                logger.info('INFO - ${opName} - Voice recording confirmed complete via API query",{
                    ...logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    resolvedVoiceSessionId,
                    voiceSessionStatus,
                    voiceSessionSubstatus,
                    retryCount,
                });
                return VoiceSessionEventType.VoiceRecordingComplete;
            }

            I/ If status is INPROGRESS, retry to wait for completion callback
            if (voiceSessionStatus === 'INPROGRESS' && retryCount < maxRetries) {
                logger.info('INFO - ${opName} - Voice recording still in progress, retrying...", {
                    ...logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    voiceSessionStatus,
                    voiceSessionSubstatus,
                    retryCount,
                    nextRetryIn: 3000,
                });
                retryCount++;
                I/ Wait 3 seconds before retrying to give Twilio time to send callback
                // eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                await new Promise((resolve) => {
                    setTimeout(resolve, 3000);
                });
            else
                logger.info('INFO - ${opName} - Voice recording status: ${voiceSessionStatus Il "UNKNOWN'}",{
                    ...logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    voiceSessionStatus,
                    voiceSessionSubstatus,
                    retryCount,
                });
                voiceSessionSuccess = true; // Got a response, stop retrying
            }
        } catch (voiceSessionErr) {
            retryCount++;
            logger.warn("WARN - ${opName} - Failed to get voice session (attempt ${retryCount})", {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                error: voiceSessionErr?.message,
                retryCount,
                willRetry: retryCount <= maxRetries,
            }];

            I/ Wait 3 seconds before retrying
            if (retryCount <= maxRetries) {
                // eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                await new Promise((resolve) => {
                    setTimeout(resolve, 3000);
                });
            }
        }
    }
    return undefined;
};

/* exported for testing only */
export const authorizationSegmentSubmitHandling = async (
    corrId: string.
    res: MicroserviceResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    opName: string.
    logData: LogData = {}
): Promise<BannerNotification I MicroserviceResponse I undefined> => {
    try {
        const vendorAvailable = await checkVoiceVendorAvailable(corrId, res, logData);
        if (vendorAvailable I=- undefined) {
            I/ Vendor is down - allow submission without voice signature
            return vendorAvailable;
        }
    } catch (voiceErr) {
        logger.warn('WARN - Voice vendor status check failed during submit for SEGMENT-
            correlationId: corrId,
            error: voiceErr?.message,
             ...logData,
        });
        return {
            type: 'alert'.
            title: 'The conference line is currently unavailable.',
            message:
                 'To proceed, please read the signature scripting to the customer. Dial [608-665-8251] using the conference feature to initiate the authorization to obtain health information.',
            dismissable: false,
        };
    }

    let voiceSignatureCallbackStatus ="${dataFieldsMap.get(dfi.VoiceSignatureCallbackStatus)?.value ?? '"}'.trim();
    const voiceSignatureAuthStatus = '${dataFieldsMap.get(dfi.VoiceSignatureStatus)?.value ??*"}".trim();

    logger.debug('Initial voice signature status check on submit', {
        ...logData,
        insuranceAppId: insuranceApp.insuranceAppId,
        voiceSignatureCallbackStatus,
        voiceSignatureAuthStatus,
        dataFieldsMapHasCallbackStatus: dataFieldsMap.has(dfi.VoiceSignatureCallbackStatus),
        dataFieldsMapHasAuthStatus: dataFieldsMap.has(dfi.VoiceSignatureStatus),
    });

    Il Check both callback status and auth status for completion
    const hasCompletedRecording =
        voiceSignatureCallbackStatus === VoiceSessionEventType.VoiceRecordingCOmplete Il
        voiceSignatureCallbackStatus === VoiceSessionEventType.DocumentSignaturesCOmplete Il
        voiceSignatureAuthStatus ==- VoiceSessionEventType.VoiceRecordingComplete Il
        voiceSignatureAuthStatus ==- VoiceSessionEventType.DocumentSignaturesComplete;

    if (IhasCompletedRecording) {
        I/ The posted Authorization payload can contain empty voice fields and temporarily overwrite
        I/ the current map value. Recover from persisted app data to avoid false negatives on submit.
        const persistedVoiceSignatureId = (() => {
            try {
                const persistedvalues: Array<1 fieldcode?: string; value?: unknown > =
                    insuranceApp.insuranceAppDataValues ?? '[]'
                );
                const persistedMatch = persistedValues.find((item) => item?.fieldCode ===dfi.VoiceSignatureID);
                const value = persistedMatch?.value;
                return typeof value ==- 'string' ? value.trim() : *';
            }catch {
                return **;
            }
        })();

        const voiceSignatureId =
            `${dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? ''}'.trim() Il persistedVoiceSignatureId;

        if (voiceSignatureId.length > 0) {
            logger.info('Voice recording not yet marked complete, querying voice session API', {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                currentCallbackStatus: voiceSignatureCallbackStatus,
            }];

            const completionStatus = await queryVoiceSessionWithRetry(
                insuranceApp,
                dataFieldsMap,
                voiceSignatureId,
                corrId,
                opName,
                logData
            );

            logger.info('Voice session query result', {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                completionStatus: completionStatus II 'UNDEFINED',
            }];

            if (completionStatus) {
                dataFieldsMap.set(
                    dfi.VoiceSignatureCallbackStatus,
                    new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus,
                );
                voiceSignatureCallbackStatus = completionStatus;
            else{
                logger.warn('Voice session API returned no completion status', {
                    ...logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                });
            }
        else(
            logger.warn('No voiceSignatureId found to query for completion status', {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
            }];
        }
    }

    if (IvoiceSignatureCallbackStatus Il voiceSignatureCallbackStatus.length === 0) {
        const appExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value ?? *';
        const voiceSignatureId = '${dataFieldsMap.get(dfi.VoiceSignatureID)?.value ??*"}".trim();

        logger.warn(
            "WARN - ${opName} - VoiceSignatureCallbackStatus undefined or empty, cannot proceed with authorization segment',
            {
                ...logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                appExperience,
                dataFieldsMapSize: dataFieldsMap.size,
                hasCallbackStatusInMap: dataFieldsMap.has(dfi.VoiceSignatureCallbackStatus),
                hasAuthStatusInMap: dataFieldsMap.has(dfi.VoiceSignatureStatus).
            }
        );
        const appResult = new AppResult(
            appResultCode.RC_VOICE_RECORDING_NOT_FOUND.
            'Recording callback status not found'
        );
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Action required: start voice recording'.
            'The application cannot be continued because a voice recording was not detected. If you have already called the access number, please ensure you have entered the access code number.'
        );
        return responseBuilderWithAppResult.BadRequest(
            res,
            [new ApiError('ERR_SERVICE_UNAVAILABLE', 'Recording callback status not found')],
            appResult
        );
    }

    return undefined;
};

export const applyHealthQuestionsReadOnlyLock = (
    segment: any.
    dataFieldsMap: Map<string, InsuranceAppDataValue>
}: void =>
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value ===AppExperience.AGENT_ASSISTED;
    if (!isAgentApp) {
        return;
    }

    Il Lock a health questions segment if it has previously been answered by the user.
    II We detect this by checking whether any FIELD-HEALTH-QUESTION-* field has a persisted answer value.
    II This check is per-segment: SEGMENT-HEALTH-QUESTIONS-CONTINUED is only locked after the
    Il user has actually answered its own questions, so it stays editable the first time through.
    Il The submit/continue button is intentionally left enabled so the user can navigate forward.
    const healthSegmentCodes = [
        'SEGMENT-HEALTH-QUESTIONS',
        'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
        TERM_LIFE_AA_HEALTH_SEGMENT_CODE,
    ];
    if (IhealthSegmentCodes.includes(segment?.segmentCode)) {
        return;
    }

    Il Only raw-question health segments lock, identified by their submit fields rather than product.
    const hasRawSubmitField = segment?.fieldGroups?.some((fg: any) =>
        fg?.dataFields?.some((df: any) => RAW_SUBMIT_HEALTH_QUESTION_FIELDS.includes(df?.fieldCode))
    ];
    if (IhasRawsubmitField)(
        return;
    }

    const hasAnsweredQuestions = segment?.fieldGroups?.some((fg: any) =>
        fg?.dataFields?. ome(
            (df: any) =>
                `${df?.fieldCode ?? *"}'.startsWith('FIELD-HEALTH-QUESTION-') && `${df?.value ?? *"}'.trim().length >0
        )
    ];

    if (IhasAnsweredQuestions) {
        return;
    }

    segment.readOnly = true;
    segment.fieldGroups?.forEach(fieldGroup: any) => {
        fieldGroup?.dataFields?.forEach(dataField: any) => {
            if (!'${dataField?.fieldcode ?? '")}'.startsWith("FIELD-SUBMIT-HEALTH-QUESTIONS')) {
                dataField.disabled = true;
            }
        });
    });
};

const buildResponseFromInsuranceApp = async (
    requestContext: RequestContext,
    navigationResponse: SegmentNavigatorResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    underwritingStatusChanged: boolean = false
): Promise<AppNavigationResponse> => {
    const { corrId } = requestContext;
    const { insuranceApp } = requestContext;
    const { nextSegment } = navigationResponse;

    logger.debug('Build Response', { correlationId: corrId });

    const resp = new AppNavigationResponse():
    resp.insuranceAppId = insuranceApp.insuranceAppId;
    resp.consumerId = insuranceApp.consumerId;
    resp.memberNumber = insuranceApp.memberNumber;
    resp.coreProduct = insuranceApp.coreProduct;
    resp.insuranceForm = insuranceApp.insuranceForm;
    resp.recordState = insuranceApp.recordState;
    resp.insuranceAppVersion = insuranceApp.insuranceAppVersion;
    resp.complete = insuranceApp.complete Il insuranceAppUtils.isReviewSegment(nextSegment.segmentCode):
    resp.submittedDate = insuranceApp.submittedDate;
    resp.createdDate = insuranceApp.createdDate;
    resp.encryptedLastFourSSN = insuranceApp.insuranceAppEncryptedLastFourSSN;
    resp.lastUpdated = insuranceApp.lastUpdatedDate;

    resp.forwardEnabled = navigationResponse.forwardEnabled;
    resp.backEnabled = navigationResponse.backEnabled;
    resp.segment = nextSegment;

    if (insuranceApp.progress) {
        resp.progress = insuranceapp.progress;
    else {
        try {
            resp.progress = JSON.parse(insuranceApp.progressJSON);
            insuranceApp.progress = resp.progress;
        } catch (err)(
            logger.error(
                `ERROR - buildResponseFromInsuranceApp failed to parse progressJSON: ${err?.message ? err.message : err}',
                {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    progressJSON: insuranceApp.progressJSON,
                    errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
                    error: err,
                }
            );
        }
    }

    resp.progress.currentSection = nextSegment.sectionNumber;
    resp.progress.currentSegment = nextSegment.segmentNumber;
    resp.progress.currentSegmentCode = nextSegment.segmentCode;
    resp.progress.currentProgItemCode = nextSegment.progressItemCode;

    Il hide the read-only current segment values from the client apps
    delete resp.progress.readOnlyCurrentSection;
    delete resp.progress.readOnlyCurrentSegment;
    delete resp.progress.readOnlyCurrentSegmentCode;
    delete resp.progress.readOnlyCurrentProgItemCode;

    nextSegment.hidden = false; I/ make sure active/current segment is not identified as hidden
    nextsegment.visited = true; I/ make sure active/current segment is identified as visited

    await insuranceAppUtils.setExpositionForSegment(
        corrId.
        nextSegment,
        new SimpleMap(dataFieldsMap),
        requestContext.tenantId
    ];
    insuranceAppUtils.setDataFieldsInResponseSegment(corrId, nextSegment, dataFieldsMap):

    delete nextsegment.progressTo; // don't include "progressTo" in what we send to CDx

    insuranceAppUtils.filterDisplayProgressItems(resp.progress, dataFieldsMap);

    await dynamicTemplateUpdater.update(requestContext, resp.segment, dataFieldsMap);

    applyHealthQuestionsReadOnlyLock(resp.segment, dataFieldsMap);

    I/ append External Application information to all responses
    insuranceAppControllerUtils.addExternalAppInfo(
        corrId.
        resp.
        dataFieldsMap,
        insuranceApp,
        underwritingStatusChanged
    ];
    insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, insuranceApp):
    insuranceAppControllerUtils.addGoogleAnalyticsData(corrId, resp, dataFieldsMap, insuranceApp):
    resp.sessionId = insuranceApp.sessionToken;

    return resp;
};

I/ Test-only export to directly validate response-building behavior without
I/ invoking full controller/orchestrator flows.
export const testOnlyBuildResponseFromInsuranceApp = buildResponseFromInsuranceApp:

/**
 * The first section/segment number fields should really be set in the form template"s
 * progress JSON. This function should ultimately be removed and a validator should be created
 * to enforce this in the automation tool
 */
const setFirstSectionAndSegmentNumbers = (respBody: AppNavigationResponse): void => {
    const p = respBody.progress as Progress;

    if (Ip.progressItemList Il p.progressItemList.length === 0) {
        return;
    }

    p.progressItemList[0].sectionNumber = 1;
    p.progressItemList[0].segmentNumber = 1;
};

export const getInsuranceAppFromRepo = async (
    res: MicroserviceResponse,
    corrId: string.
    insuranceAppId: string,
    isUpdate: boolean,
    logData: Record<string, unknown> = {},
    overRideCheck: boolean I undefined = undefined,
    redirectId: string I undefined = undefined
): Promise<InsuranceApplication I MicroserviceResponse> => {
    const user = getUserFromJwt();
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId):

    if (undefined === tenantId Il tenantId === null) {
        logger.warn("Forbidden: Missing X-TENANT-ID header', {
            correlationId: corrId,
            actorId: user,
            tenantId.
            schema,
        });
        return responseBuilder.Forbidden(res, [
            new ApiError(
                'ERR_TENANT_ID_REQUIRED',
                'X-TENANT-ID header with valid tenant ID is required',
                'X-TENANT-ID'
            ),
        ]);
    }

    Il if Insurance App does not exist for the specified consumer, in the tenant in the JWT, return 404
    let insuranceApp: InsuranceApplication;
    if (redirectId)↑
        insuranceApp = await insuranceAppRepo.getInsuranceAppInfoFromRedirectAsync(
            corrId,
            schema,
            redirectId,
            tenantId
        );
    else
        insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId.
            logData
        );
    }

    if (undefined === insuranceApp) {
        logger.warn('getInsuranceAppFromRepo - unable to retrieve insurance app', {
            corrId,
            insuranceAppId,
            ...logData,
        });
        I/ 404 Not Found - The specified Insurance Application is not defined, or not assigned to the specified Tenant.
        return responseBuilder.NotFound(res):
    }

    Il if we got here from a redirect URL, read the Insurance App ID
    if (!insuranceAppId) {
        insuranceAppId = insuranceApp.insuranceAppId;
    }

    const insuranceFormId = insuranceApp.insuranceForm.formId;
    const insuranceFormName = '${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
    logger.debug('Insurance App ${insuranceApp.insuranceAppId} found in state ${insuranceApp.recordState}", {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceFormId: insuranceApp.insuranceForm.formId,
        insuranceFormName: '${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}",
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    Il if Insurance App is not in "In Progress" and not "Idle" state, return 40O, cannot edit
    I/ add over ride check
    if(
        isuUpdate &&
        isConsumerRole()&&
        APP_STATE_IN_PROGRESS I== insuranceApp.recordstate &&
        APP_STATE_STARTED !== insuranceApp.recordstate &&
        loverRideCheck
    ] {
        logger.warn(
            "WARN - getInsuranceAppFromRepo - Cannot update Insurance Application
            {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceFormId,
                insuranceFormName,
                insuranceAppId: insuranceApp.insuranceAppId,
                ...logData,
            }
        );
        // // 400 Bad Request - The specified Insurance Application is not in the "In Progress" or "Idle" state.
        // return responseBuilder.BadRequest(res, [
        //   new ApiError(
        //     "ERR_INSURANCE_APP_NOT_EDITABLE",
        //     `The Insurance Application specified cannot be edited. Insurance State: "${insuranceApp.recordState}"",
        //     "insuranceAppId"
        //   ],
        // );
        I/ 404 Not Found - The specified Insurance Application is not in the "In Progress" or
        return responseBuilder.NotFound(res):
    }

    Il read the insurance application's segments from the database
    insuranceApp.segments = await insuranceSegmentRepo.getSegmentsForInsuranceAsync(corrId, schema, insuranceAppId);

    insuranceAppControllerUtils.inflateProgress(corrId, insuranceApp):

    return insuranceApp;
};

export const validateSessionAuthentication = (
    appExperience: AppExperience,
    insuranceApp: InsuranceApplication,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse,
    validateSession = true // default to true, if not provided
): MicroserviceResponse I undefined => {
    // if DTC experience,
    if (appExperience === AppExperience.DIRECT_TO_CONSUMER) {
        if (validateSession) {
            I/ make sure session ID in header matches session ID on application record,
            I/ otherwise return 404 to avoid leaking existence of application record
            if ((logData.sessionId as string)?.localeCompare(insuranceApp.sessionToken) !== 0) {
                logger.warn("WARN - ${opName}, Invalid Session ID for application`, {
                    appSessionId: insuranceApp.sessionToken,
                    ...logData,
                });
                return responseBuilder.NotFound(res);
            }
        }
    else {
        I/ for AA experience, check no session required for application (agents cannot update DTC applications)
        // eslint-disable-next-line no-lonely-if
        if (insuranceApp.sessionToken) {
            logger.warn("WARN - ${opName}, Agent attempt to access DTC application with a Session ID',{
                appSessionId: insuranceApp.sessionToken,
                ...logData,
            }];
            return responseBuilder.Forbidden(res, [
                new ApiError('ERR_NOT_AUTHORIZED', 'Consumer initiated application cannot be accessed by agents').
            ]];
        }
    }
    logger.info('Authenticated access to application', { ...logData });
    Il getting here means authentication checks have passed, allow request to continue!
    return undefined;
};

export const validateAgentOrganizationAuthorization = (
    appExperience: AppExperience,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse
): MicroserviceResponse I undefined => {
    I/ if Agent-Assisted experience, check dfi.StartAppPartnerContractNumber in application matches org contract number of agent
    if (appExperience === AppExperience.AGENT_ASSISTED) {
        const partnerContractNumber =dataFieldsMap.get(dfi.StartAppPartnerContractNumber)?.value;
        if (partnerContractNumber I== logData.orgContractNumber) {
            logger.warn(
                "WARN - ${opName}, Agent attempt to access application with mismatching partner contract number'.
                {
                    applicationPartnerContractNumber: partnerContractNumber,
                    ...logData,
                }
            );
            return responseBuilder.Forbidden(res, [
                new ApiError(
                    'ERR_NOT_AUTHORIZED',
                    'Agent cannot access application that does not match their organization contract number'
                ),
            ]];
        }
    }
    return undefined;
};

export const validateAgentLicenseAuthorization = async (
    appExperience: AppExperience,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse
): Promise<MicroserviceResponse I undefined> => {
    Il For Agent-Assisted experience, validate the license of the current agent trying to access the application
    Il if it differs from the agent that started the application
    if (appExperience === AppExperience.AGENT_ASSISTED) {
        const startingAgentId = dataFieldsMap.get(dfi.StartAppAgentId)?.value;
        const currentAgentId = logData.agentId as string;
        const productCode = dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value;
        const state = dataFieldsMap.get(dfi.ApplicantMailingAddressState)?.value;
        if (currentAgentId !== startingAgentId) {
            const agentLicense: AgentLicense = await agentService.validateAgentLicense(
                currentAgentId,
                state,
                productCode,
                logData
            );
            if (!agentLicense?.validLicense) {
                logger.warn("WARN - ${opName}, Agent attempt to access application with invalid license',{
                    state,
                    productCode,
                    currentAgentId,
                    startingAgentId,
                    ...logData,
                });
                return responseBuilder.Forbidden(res, [
                    new ApiError('ERR_NOT_AUTHORIZED', 'Agent cannot access application with invalid license'),
                ]);
            }
        }
    }
    return undefined;
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to create a new insurance application with the necessary segments
 * and data to then be completed by the user (consumer or agent).  ))(
 * applications will have a session token generated for them to track the user
 * session but AA applications will not.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 */
export const createInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    I/ eslint-disable-next-line no-underscore-dangle
    const showFID = req.query._fid as string:
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const schema = logData.schema as string;

    Il get the info for the tenant, or TruStage if no Tenant ID specified
    try {
        I/ find a FICUS core product configured to start applications with the Life ProductCodespecified
        const productCode = req.body?.productCode;
        if (undefined === productCode) {
            logger.warn('${opName} - missing or invalid productCode', { correlationId: corrId, productCode });
            return responseBuilder.BadRequest(res, [
                new ApiError('INVALID_PRODUCT_CODE', 'Missing or Invalid productCode.'),
            ]];
        }

        I/ find a FICUS core product configured to start applications with the Life ProductCodespecified
        const coreProduct = await fetchProductForProductCode(corrId, productCode, tenantId.req, logData):
        if (undefined === coreProduct) {
            logger.warn('${opName} - core product not found', { correlationId: corrId, productCode });
            return responseBuilder.BadRequest(res, [
                new ApiError('UNAVAILABLE_PRODUCT_CODE', 'No product defined for productCode.'),
            ]];
        }

        I/ find the Form ID of the active form for the FICUS core product
        // const insuranceFormId = await insuranceAppRepo.getFormIdForCoreProduct(corrId, schema, coreProduct.id, tenantId, logData):
        const formTemplateType = 'DIX-${appExperience}";
        const insuranceFormId = await dlxAppFormMgmtApiClient.getFormIdForProduct(
            corrId,
            coreProduct.id,
            tenantId,
            formTemplateType,
            logData
        );
        logger.debug('Form ID for Core Product for Product Code', { insuranceFormId, productCode, logData });

        I/ create an Insurance Application based on the form
        const insuranceApp = await getInsuranceAppFromTemplate(corrId, tenantId, schema, insuranceFormId, res, logData);
        if (isMicroserviceResponse(insuranceApp)) {
            return insuranceApp:
        }

        insuranceApp.recordState = APP_STATE_STARTED;

        logData = {
            insuranceAppId: insuranceApp.insuranceAppId,
            productId: insuranceApp.coreProduct.productId,
            ...logData,
        };

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId.
            jwt: undefined,
            contractNumber: logData.contractNumber as string,
            schema,
            originalDataFields: new Map(),
            additionalContext: {
                tenantZip: logData.tenantDefaultZip as string.
            },
            logContext: logData,
        };

        I/ save the FICUS core product specification within the application for reference
        insuranceApp.coreProductSpecificationJSON = coreProduct ? coreProduct.specificationJSON: null;

        insuranceApp.externalSystem = 'TruStage'; Il currently we only create insurance applications for TruStage Life systems

        I/ create the segments collection for the application based on the segment templates
        Il (make sure the insuranceAppId is set first so it can be set for each segment created)
        insuranceApp.segments = await insuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync(
            corrId,
            schema,
            insuranceApp,
            logData.tenantLegalName as string
        );

        I/ parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData):

        // build/populate "progress" section
        logger.info('InsuranceApp Progress', {
            ...logData,
            progressJSON: insuranceApp.progressJSON,
        });

        await progressupdater.updateprogressonstart(requestcontext, insuranceApp, new Map();

        I/ extract data fields with any pre-set values from the insurance form segment structures and add to data field map
        const dataFieldsMap = insuranceAppControllerUtils.extractDataFieldsFromSegments(corrId, insuranceApp):

        // add media URL to application
        dataFieldsMap.set(
            dfi.CoreProductMediaUrl,
            new InsuranceAppDataValue(dfi.CoreProductMediaUrl, coreProduct?.mediaUrl ?? '")
        );

        II see if there is a SEGMENT-FINAL-RATE segment in the segments, and if so, add to the data field map of the application
        const finalRatesSegment = insuranceApp.segments.find(segment) => segment.segmentcode
        if (finalRateSegment) {
            dataFieldsMap.set(
                dfi.FinalRatesSectionNumber,
                new InsuranceAppDataValue(dfi.FinalRatesSectionNumber, '${finalRateSegment.sectionNumber}")
            );
            dataFieldsMap.set(
                dfi.FinalRatesSegmentNumber,
                new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, "${finalRateSegment.segmentNumber}")
            );
        }

        // verify required fields
        const verifyRequired = insuranceAppService.verifyRequiredAppFields(
            opName,
            corrId,
            req.body.
            insuranceApp,
            dataFieldsMap.
            >>>
        );
        if (isMicroserviceResponse(verifyRequired)) {
            return verifyRequired as MicroserviceResponse;
        }

        I/ validate any optional fields that require specific or legitimate values
        const validateOptional = insuranceAppService.validateAppFields(
            opName,
            corrId,
            req.body.
            insuranceApp,
            dataFieldsMap.
            >>>
        );
        if (isMicroserviceResponse(validateOptional)) {
            return validateOptional as MicroserviceResponse;
        }

        insuranceApp.productCode = productCode;
        dataFieldsMap.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)
        );

        I/ set any data fields from product config that we may need
        let serviceProvider = 'TruStage';
        try {
            const productSettingsMap = productConfigUtils.createMapOfSpecificationValues(
                insuranceApp.coreProductSpecificationJSON
            );
            if (productSettingsMap.has('INSURANCE-PROVIDER')) {
                serviceProvider = productSettingsMap.get('INSURANCE-PROVIDER'):
            }
            logger.info('${opName} - Service Provider: ${serviceProvider}', {
                coreProductId: insuranceApp.coreProduct.productId,
                logData,
            }];

            if (productCode === '2016 SITERM80') {
                dataFieldsMap.set(dfi.ProductMaxCoverage, new InsuranceAppDatavalue(dfi.ProductMaxCoverage, '100000');
            else{
                dataFieldsMap.set(
                    dfi.ProductMaxCoverage,
                    new InsuranceAppDataValue(dfi.ProductMaxCoverage,
                );
            }

            dataFieldsMap.set(
                dfi.LifeInsuranceProductName,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductName.productSettingsMap.get('CORE-PRODUCT-NAME'))
            );

            dataFieldsMap.set(
                dfi.StartAppUr1StartOver,
                new InsuranceAppDataValue(
                    dfi.StartAppUr1StartOver,
                    productSettingsMap.get('LIFE-START-OVER-URL') II 'trustage.com*
                )
            );
            dataFieldsMap.set(
                dfi.StartAppUrlSource,
                new InsuranceAppDataValue(
                    dfi.StartAppUrlSource.
                    productSettingsMap.get('LIFE-SOURCE-URL') II 'trustage.com'
                )
            );
            dataFieldsMap.set(
                dfi.StartAppUrlCancel,
                new InsuranceAppDataValue(
                    dfi.StartAppUrlCancel.
                    productSettingsMap.get('LIFE-CANCEL-APP-URL') II 'trustage.com*
                )
            );

            dataFieldsMap.set(
                dfi.StartAppPhoneHeader,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneHeader,
                    productSettingsMap.get('LIFE-HEADER-PHONE-NUMBER') II '833-374-1549'
                )
            );
            dataFieldsMap.set(
                dfi.StartAppPhoneContact,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneContact,
                    productSettingsMap.get('LIFE-CONTACT-PHONE-NUMBER') II '833-492-1398'
                )
            );
            dataFieldsMap.set(
                dfi.StartAppPhoneConfirm,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneConfirm,
                    productSettingsMap.get('LIFE-CONFIRMATION-PHONE-NUMBER') II '833-492-1397`
                )
            );
            dataFieldsMap.set(
                dfi.StartAppPhoneDecline,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneDecline,
                    productSettingsMap.get('LIFE-DECLINE-PHONE-NUMBER') II '833-492-1399'
                )
            );
        } catch {
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_READING_PRODUCT', 'The core product could not be read', ''),
            ]];
        }

        I/ if not an Agent-Assisted application,
        if (appExperience !== AppExperience.AGENT_ASSISTED) {
            insuranceApp.sessionToken = uidV4(): I// generate a "session ID" for the application record
        }

        dataFieldsMap.set(dfi.IdentityInfoLocked, new InsuranceAppDataValue(dfi.IdentityInfoLocked, 'false')):
        dataFieldsMap.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'false'));

        I/ Store the application experience type so it can be retrieved later for voice signature resume
        dataFieldsMap.set(
            dfi.ApplicationExperience,
            new InsuranceAppDataValue(dfi.ApplicationExperience, appExperience)
        );

        dataFieldsMap.set(dfi.FormCategory, new InsuranceAppDataValue(dfi.FormCategory, formCategories.TermLife));

        dataFieldsMap.set(
            dfi.LifeInsuranceServiceProvider,
            new InsuranceAppDataValue(dfi.LifeInsuranceServiceProvider, serviceProvider)
        );

        I/ retrieve state/city if postalCode is provided but state is not
        let stateAbbr = req.body?.applicant?.state;
        const zipCode = req.body?.applicant?.postalCode;
        let city = req.body?.applicant?.city:
        if (IstateAbbr && zipCode) {
            const location = await insuranceAppService.fetchLocationFromZip(corrId, tenantId, zipCode, logData);
            if (!location.state)(
                logger.warn('${opName} - State not found for provided zip ${zipCode}', {zipCode, ...logData }):
                return responseBuilder.BadRequest(res, [
                    new ApiError('ERR_STATE_NOT_FOUND', 'The state could not be found for the Zip Code specified.'),
                ]);
            }
            stateAbbr = location.state;
            if (location.city) {
                city = location.city:
            }
        }

        I/ map common request fields to the application data field map
        insuranceAppService.mapCommonRequestFieldsToApp(req.body, dataFieldsMap, coreProduct):

        I/ map CAS V1 request fields to the application data field map
        await insuranceAppService.mapCASV1RequestFieldsToApp(corrId, req.body, insuranceApp, dataFieldsMap, {
            state: stateAbbr,
            city.
        });

        if (productCode === '2016 GA Whole Life') {
            Il if there are no health questions for the product, we can proceed without them
            logger.debug('No Health Questions for product', { correlationId: corrId.productCode });
        else
            I/ get Health Questions for the application
            const isProductUsingRawQuestions =
                productCode?.includes('MSIWLALB') Il isTermLifeAaRawQuestions(productCode, appExperience) Il false;
            dataFieldsMap.set(
                dfi.UsesRawHealthQuestions,
                new InsuranceAppDataValue(dfi.UsesRawHealthQuestions, '${isProductUsingRawQuestions}")
            );

            const hqResp = isProductUsingRawQuestions
                ? await ipaapiClient.getRawHealthQuestions(corrId, productCode, stateAbbr)
                : await ipaApiClient.getHealthQuestions(corrId, productCode, stateAbbr);
            if (hqResp?.result?.code === 0) {
                const payload = hqResp?.payload;
                logger.debug('Health Questions read', { correlationId: corrId, payload }):
                if (undefined I== payload?.questions) {
                    Il if we have health questions, set them in the application
                    insuranceApp.healthQuestionsJSON = JSON.stringify(payload?.questions):
                }
            }
            if (undefined === insuranceApp.healthQuestionsJSON) {
                logger.error('ERROR - Health Questions not found', {
                    correlationId: corrId.
                    productCode,
                    stateAbbr.
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError('ERR_SERVICE_UNAVAILABLE', 'Application Health Questions not found').
                ]);
            }
        }

        insuranceApp.redirectId = uuidv4(); I/ generate a redirect ID for the new record
        insuranceApp.redirectUseLimit = Number.parseInt(process.env.REDIRECT_URL_MAX_USES ??*1', 10);

        I/ Get a Quote for the app and save with the application
        const quote = await insuranceAppService.getQuoteForApp(corrId, dataFieldsMap, insuranceApp, logData):

        // validate any rider fields against quote
        const validateRidersResponse = insuranceAppService.validateRiderFields(
            opName,
            corrId,
            req.body.
            quote,
            insuranceApp,
            dataFieldsMap.
            >>>
        );
        if (isMicroserviceResponse(validateRidersResponse)) {
            return validateRidersResponse as MicroserviceResponse;
        }

        for (let i = O; i < insuranceApp.segments.length; i++) {
            const segment = insuranceApp.segments[il;
            segment.segmentJsonObj.captchaRequired = false;
        }

        const resp = await saveInsuranceAppOnStart(req, res, undefined, requestContext, dataFieldsMap);
        if (resp) {
            return resp;
        }

        // let Life services know we are starting an application
        try↑
            const apiError = await ipaApiClient.createApp(insuranceApp, dataFieldsMap, corrId, logData);
            if (apiError)(
                return responseBuilder.BadRequest(res, [apiErrorl);
            }

            I/ reattach data fields to insurance application
            insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

            const now = moment(new Date()).format('YY-MM-DDTHH:mm:ss.SSZ');
            const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, 'TruStage', now);
            if (cnt I== 1) {
                logger.error(
                    'ERROR - updateInsuranceAppAsync: Cannot update Insurance Application with Life App Info'.
                    {
                        correlationId: corrId,
                        tenantId,
                        schema,
                        insuranceFormId,
                        insuranceAppId: insuranceApp.insuranceAppId,
                    }
                );
                return responseBuilder.InternalServerError(res);
            }
        } catch (err)(
            logger.error(`ERROR - creating App in Life services: ${err?.message ? err.message : err}',{
                correlationId: corrId,
                tenantId,
                schema,
                error: err,
            }];

            return responseBuilder.InternalServerError(res);
        }

        // FUTURE: produce EVENT_TYPE_INSURANCE_APP_CREATED event

        // produce EVENT_TYPE_INSURANCE_APP_STARTED event (this will be consumed to populate the application asynchronously with the rest of the data values provided)
        logger.info("Publish event: ${EVENT_TYPE_INSURANCE_APP_STARTED}", {
            correlationId: corrId,
            tenantId.
            tenantSchema: schema.
            ficusInsuranceAppId: insuranceApp.insuranceAppId,
            redirectId: insuranceApp.redirectId,
            coBrandingContractNumber: insuranceApp.coBrandingContractNumber,
        });
        const eventPayload = {
            ficusInsuranceAppId: insuranceApp.insuranceAppId,
            redirectId: insuranceApp.redirectId,
            coBrandingContractNumber: insuranceApp.coBrandingContractNumber,
            tenantId.
            schema,
            correlationId: corrId,
        };
        await entityStateHubProducer.publishEvent(
            pkgJson.name,
            EVENT_TYPE_INSURANCE_APP_STARTED,
            corrId,
            eventPayload,
            1, I/ event payload version
            null, I/ no JWT
            schema
        );

        // build response
        const respBody: any = {
            applicationId: insuranceApp.externalAppId, I/ return the CAS App ID (not FICUS App ID) so external client can reference application in CASv2 service endpoints
            I/ add '&pid' param if co-branding partner ID
            url: '${process.env.REDIRECT_URL_BASE}?rid=${insuranceApp.redirectId}${
                undefined I== insuranceApp.coBrandingContractNumber &&insuranceApp.coBrandingContractNumber !== null
                    ? '&pid=${insuranceApp.coBrandingContractNumber}"
                    ; ` `
            }`,
        };

        if (undefined !== insuranceApp && undefined I== respBody) {
            if (undefined !== showFID) {
                respBody.fid = insuranceApp.insuranceAppId;
            }
            I/ for agent-assisted, always include separate field for FICUS AppID and Redirect ID
            if (appExperience === AppExperience.AGENT_ASSISTED) {
                respBody.fid = insuranceApp.insuranceAppId;
                respBody.rid = insuranceApp.redirectId;
            }
            logger.info('${opName} --> successful', logData):
        }

        Il manually send response so payload is not embedded in our standard response structure.
        // we want to mimic the response of the CAS V1 StartApp service endpoint for 200 responses.
        res.set('content-type', 'application/json');
        return res.status(200).send(respBody);
    } catch (err) {
        logger.info('${opName} --> failed`, { correlationId: corrId });

        if (err?.message?.toLowerCase()?.includes('converting data')) {
            logger.warn('${opName} - Error: ${err.message}', logData);
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)]);
        }
        if (err?.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn('${opName} - Error: ${err.message}', logData);
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)1);
        }
        if (
            err?.message?.tolLowercase()?.includes('foreign key constraint') &
            err?.message?.toLowerCase()?.includes('insurance_form_id')
        ) {
            logger.warn('${opName} - Unknown Insurance Form ID: ${err.message}', logData):
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_APP_FORM_ID_UNKNOWN', 'Insurance Form ID not found', 'X-INSURANCE-FORM-ID'),
            ]];
        }

        logger.error('${opName} - EXCEPTION - unknown Error', {
            message: err.message.
            error: err,
            ...logData,
        });

        return responseBuilder.InternalServerError(res);
    }
};

/* exported for testing only */
export const updateAuthorizationSegment = async (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string.
    logData: LogData
): Promise<CasUpdateResult> => {
    const permissionsResult = await ipaApiClient.updatePermissions(insuranceApp, dataFieldsMap.corrId, logData);
    if (appResultCode.RC_SUCCESS I== permissionsResult.appResultCode) {
        return permissionsResult;
    }
    return ipaApiClient.updateTermsAndConditions(insuranceApp, dataFieldsMap, corrId, logData);
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to update an insurance application. AA applications will NOT have
 * a session token generated for them and can only be updated by agents from the
 * same organization (checked via partner contract number in application data
 * fields), while DTC applications require a session token that must match the
 * one stored on the application record.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 * @returns
 */
export const updateInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'TruStage';

    try {
        const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, true, logData, false);
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        I/ validate session or agent authentication and authorization to update this application
        const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation) {
            return authValidation;
        }

        if (insuranceAppUtils.isAppExpired(insuranceApp)) {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp.'Expired', user);
            return responseBuilder.NotFound(res);
        }

        /*
         * We will collect the IP as *soon* as we have it as part of the
         * update call. Confirmed that 'req.ip' is the same as `req.ips[0]`,
         * which is the IP of the client's browser (hopefully).
         */
        if (!insuranceApp.encryptedIpAddress && req.ip) {
            const { ipAddress, encryptedIpAddress } = await getIPAddress(corrId, req);

            logger.info('INFO - Setting the Encrypted IP address and sending it to CAS unencrypted.');
            insuranceApp.ipAddress = ipAddress;
            insuranceApp.encryptedIpAddress = encryptedIpAddress;
        }

        lll FUTURE: consider implementing a changes tracker if more fields involved into triggering of InsuranceApplication.ContentUpdated event

        const insuranceFormId = insuranceApp.insuranceForm.formId;
        const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
        logger.debug('Read ${insuranceApp.segments.length} segments from database`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        Il parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData):
        logger.debug('Inflated segments', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        I/ build a map of the existing insurance application data fields
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        I/ validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        I/ make a copy of the original map for the dynamic field updater
        const originalDataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            corrId,
            insuranceApp
        );

        let underwritingStatusChanged = false;
        const prevUnderwritingStatus = insuranceApp.externalUnderwritingStatus;

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            originalDataFields: originalDataFieldsMap,
            requestDataValues: req.body.dataValues,
            tenantId.
            jwt: getJwt(req),
            contractNumber: getContractNumberFromJwt().
            schema,
        };

        const navigationRequest: NavigationRequest = req.body as NavigationRequest;
        const currentSegment: InsuranceSegment =insuranceAppUtils.getCurrentSegment(insuranceApp, req.body);
        logger.debug('Current Segment ${currentSegment.segmentCode}', { correlationId: corrId});

        Il log enough details about the request to fully reproduce it for diagnostic purposes
        logDiagnosticDetails(requestContext, navigationRequest);

        const lockResult = checkLockSensitiveFields(corrId, navigationRequest.dataValues, dataFieldsMap, logData);
        if (lockResult)(
            logger.info('${opName} - expiring app which triggered a lock condition', {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp."Declined', user);
            insuranceApp.resultCode = lockResult.code;
            await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                corrId,
                schema,
                insuranceApp.insuranceAppId,
                insuranceApp.resultCode,
                insuranceApp.recordState,
                >>>>
            );
            return responseBuilderWithAppResult.BadRequest(res, [], lockResult);
        }

        if (navigationRequest.mode !== MODE_NONE && navigationRequest.mode I== MODE_SAVE) {
            logger.warn(
                `${opName} InsuranceApp Navigation Mode - unsupported Mode ${navigationRequest.mode} was sent cannot guarantee results',
                {
                    correlationId: corrId.
                    actorId: user,
                    tenantId,
                    schema,
                    insuranceFormId,
                    insuranceFormName,
                    insuranceAppId: insuranceApp.insuranceAppId,
                }
            );
        }

        if (navigationRequest.mode === MODE_NONE) {
            navigationRequest.dataValues = undefined;
        }
        let updatesRequired = false;
        let redirectResult;
        let submitAuthBanner: BannerNotification I undefined;

        if (navigationRequest.mode !== MODE_NONE) {
            I/ perform (in-memory) update of the insurance app data
            const updateResult = await updateInsuranceAppData(
                requestContext,
                navigationRequest,
                currentSegment,
                dataFieldsMap,
                req,
                >>>
            );
            if (isMicroserviceResponse(updateResult)) {
                return updateResult;
            }

            I/ update External Application based on segment submitted
            let casUpdateResult: CasUpdateResult;
            let updateQuote = false;
            const updatePermissionsOnTermsSegment = productMatchesType(
                insuranceApp,
                productTypes.Life,
                productSubtypes.GAWL
            );
            const updatePermissionsOnHealthSegment = productMatchesType(
                insuranceApp,
                productTypes.Life,
                productSubtypes.Whole
            );
            logger.debug(`Update External App for Segment ${currentSegment.segmentCode}', {
                correlationId: corrId,
            }];
            if (currentSegment.segmentCode ==- 'SEGMENT-BENEFICIARIES-INFO') {
                casUpdateResult = await ipaapiClient.updateBeneficiaries(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if(
                currentSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS' Il
                currentSegment.segmentCode == 'SEGMENT-HEALTH-QUESTIONS-CONTINUED' Il
                currentSegment.segmentCode === TERM_LIFE_AA_HEALTH_SEGMENT_CODE
            ) {
                casUpdateResult = await ipaapiClient.updateUnderwriting(insuranceApp, dataFieldsMap, corrId, logData);
                if(
                    updatePermissionsOnHealthSegment &&
                    currentSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED'
                ) {
                    casUpdateResult = await ipaApiClient.updatePermissions(
                        insuranceApp,
                        dataFieldsMap,
                        corrId,
                        logData
                    );
                }
                updateQuote = casUpdateResult.updateQuote;
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-PERSONAL-INFO') {
                casUpdateResult = await ipaapiClient.updateInsuredInfo(insuranceApp.dataFieldsMap, corrId, logData);
                const appStatusLower = insuranceApp.externalAppStatus?.toLowerCase();
                const researchStatusLower = insuranceApp.externalInsuredStatus?.toLowerCase():
                if(
                    (researchStatusLower ==- 'suspectedfraudbadactor' Il
                        researchStatusLower === 'suspectedfraudidentityverification') &&
                    appStatusLower === 'inprogress'
                ) {
                    const contactInfoBadActorAttempts =dataFieldsMap.get(dfi.ContactInfoBadActorAttempts)?.value;
                    if (undefined === contactInfoBadActorAttempts) {
                        dataFieldsMap.set(
                            dfi.ContactInfoBadActorAttempts,
                            new InsuranceAppDataValue(dfi.ContactInfoBadActorAttempts, '1')
                        ];
                    else{
                        dataFieldsMap.set(
                            dfi.ContactInfoBadActorAttempts,
                            new InsuranceAppDataValue(
                                dfi.ContactInfoBadActorAttempts,
                                (Number.parseInt(contactInfoBadActorAttempts, 10) + 1).toString()
                            )
                        ];
                    }
                }
                updatesRequired = true;
            )else if (
                currentSegment.segmentCode === 'SEGMENT-ADDITIONAL-INFO' II
                currentSegment.segmentCode === 'SEGMENT-REPLACEMENT-INFO*
            ) {
                casUpdateResult = await ipaapiClient.updateInsuredInfo(insuranceApp.dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-PAYMENT-METHOD') {
                ipaApiClient.updateBillingMethod(dataFieldsMap);
                updatesRequired = true;
            )else if (
                currentSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS' II
                currentSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC'
            ) {
                I/ update the separate Billing Freq & Amount data fields based on passed in combination Payment-Amount-Freq field
                const paymentAmountFreq = dataFieldsMap.get(dfi.PaymentAmountFreq)?.value;
                if (undefined I== paymentAmountFreq) {
                    const components = paymentAmountFreq.split(' '); I/ value is a "blank-space-separated" combination of "cost" and "frequency"
                    logger.info(
                        "BILLING: val: "${paymentAmountFreq}", Cost: ${components[0]}, Freq: ${components[1]}`,
                        { correlationId: corrId }
                    );
                    dataFieldsMap.set(
                        dfi.BillingFrequency,
                        new InsuranceAppDataValue(dfi.BillingFrequency, components[1])
                    );
                    dataFieldsMap.set(dfi.BillingAmount, new
                    Il set "Cost" field displayed in Summary Segment
                    dataFieldsMap.set(
                        'FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY',
                        new InsuranceAppDataValue(
                            'FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY',
                            components[0] /* + " " + components[1].toLocaleLowerCase() */
                        ]
                    );
                    Il adjust any "Rider Premium Amount" fields based on the payment frequency
                    try {
                        const quote = JSON.parse(insuranceApp.quoteJSON);
                        insuranceAppService.setRiderPremiumsFromQuote(dataFieldsMap.insuranceApp, quote, corrId);
                    ) catch (err) {
                        logger.error('ERROR - ${opName} Parsing Quote attached to application: ${err.message}`, {
                            error: err.
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                        });
                    }
                }

                casUpdateResult = await ipaapiClient.updateBilling(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;

                I/ check that update did not result in coverage maxed out
                const appSubStatusLower = insuranceApp.externalAppSubStatus?.toLowerCase();
                const researchStatusLower = insuranceApp.externalInsuredStatus?.toLowerCase():
                if (appSubStatusLower === 'coveragemaxedout' Il researchStatusLower ==-''maxcoveragereaChed'){
                    // return 400 w/ resultCode 703
                    const ageResult = new AppResult(
                        appResultCode.RC_PAY_DATE_MAX_COVERAGE,
                        'Pay Date not eligible due to max coverage'
                    );
                    ageResult.setBanner(
                        bannerType.ERROR,
                        false,
                        'Please select another Payment Date',
                        'By selecting a payment date after your birthday you have exceeded the maximum coverage limit for that age. Please select another payment date before your upcoming
                        "FIELD-PAYMENT-DATE',
                        'Select a payment date before your birthday'
                    );

                    insuranceApp.resultCode = ageResult.code;
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordState,
                        >>>>
                    );
                    return responseBuilderWithAppResult.BadRequest(res, [l, ageResult);
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-TL-ADJUST-COVERAGE') {
                const adjustCoverage =dataFieldsMap.get(dfi.CoverageAdjustApproval)?.value?.toLowerCase();
                logger.info('Adjust Coverage', {
                    correlationId: corrId.
                    adjustCoverage,
                    extAppId: insuranceApp.externalAppId,
                    ...logData,
                });
                if (adjustCoverage === 'true') {
                    const newCoverageStr = `${dataFieldsMap.get(dfi.AdjustedCoverage)?.value}';
                    Il parse to number and format back, to include dollar sign and two decimal places
                    const newCoverageMonthlyPremium = Number.parseFloat(
                        dataFieldsMap.get(dfi.AdjustedCoverageMonthlyPremium)?.value
                    );
                    const newCoverageMonthlyPremiumStr =newCoverageMonthlyPremium?.toLocaleString('en-US', {
                        style: 'currency',
                        currency: 'USD',
                    });

                    dataFieldsMap.set(
                        dfi.LifeInsuranceProductCoverage,
                        new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, newCoverageStr)
                    );
                    dataFieldsMap.set(
                        dfi.BillingAmount.
                        new InsuranceAppDataValue(dfi.BillingAmount, newCoverageMonthlyPremiumStr)
                    );
                    dataFieldsMap.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Monthly')):
                    I/ fix for Bug 2987357: adjust the current Payment Frequency field value tomatch the new Billing amount & frequency set
                    dataFieldsMap.set(
                        dfi.PaymentAmountFreq.
                        new InsuranceAppDataValue(dfi.PaymentAmountFreq, '${newCoverageMonthlyPremiumStr} Monthly")
                    );
                    logger.info('BILLING: Adjust Coverage Values', {
                        correlationId: corrId,
                        newCoverage: newCoverageStr,
                        freq: 'Monthly',
                        newPremium: newCoverageMonthlyPremiumStr,
                        extAppId: insuranceApp.externalAppId,
                        ...logData.
                    });
                    casUpdateResult = await ipaApiClient.updateCoverage(insuranceApp,
                    updatesRequired = true;
                }
                if (adjustCoverage === 'false') {
                    // return 400 w/ resultCode 145
                    const adjustResult = new AppResult(
                        appResultCode.RC_UNDESIRED_COVERAGE,
                         'User declined adjusted max coverage amount'
                    );
                    adjustResult.redirect = true;
                    ((adjustResult.redirectUrl = insuranceAppUtils.urlWithHttps(
                        dataFieldsMap.get(dfi.StartAppUr1Source)?.value,
                         *trustage.com'
                    )),
                        (insuranceApp.resultCode = appResultCode.RC_UNDESIRED_COVERAGE));
                    insuranceApp.recordState = APP_STATE_CANCELED;
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordState,
                        >>>>
                    );
                    return responseBuilderWithAppResult.BadRequest(res, [l, adjustResult):
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
                logger.debug('Review Segment', {
                    correlationId: corrId.
                    fieldCnt: req.body?.dataValues.length,
                    extAppId: insuranceApp.externalAppId,
                    ...logData,
                });
                Il if user edited coverage amount, we need to update the CAS app with the new coverage amount
                if (req.body?.dataValues.length > 0) {
                    let coverage: string:
                    let premium: string;
                    I/ eslint-disable-next-line no-restricted-syntax
                    for (const dataField of req.body.dataValues) {
                        if (dataField.fieldCode =-- 'FIELD-INSURANCE-COVERAGE') {
                            coverage = '${dataField.value}";
                            dataFieldsMap.set(
                                dfi.LifeInsuranceProductCoverage,
                                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage.
                            );
                        }
                        if (dataField.fieldCode =-- 'FIELD-BILLING-AMOUNT') {
                            premium = "${dataField.value}';
                            dataFieldsMap.set(dfi.BillingAmount, new InsuranceAppDatavalue(dfi.BillingAmount, premium);
                        }
                    }
                    Il if user edited coverage amount
                    if (undefined !== coverage && undefined !== premium) {
                        const billFreq = dataFieldsMap.get(dfi.BillingFrequency)?.value ??'Monthly'; // Coverage Adjust does not allow billing frequency to be changed, just coverage amount & premium
                        dataFieldsMap.set(
                            dfi.PaymentAmountFreq.
                            new InsuranceAppDataValue(dfi.PaymentAmountFreq, '${premium} ${billFreq}")
                        ];
                        logger.info('BILLING: Adjust Coverage Values', {
                            correlationId: corrId,
                            newCoverage: coverage,
                            billFreq,
                            newPremium: premium,
                            extAppId: insuranceApp.externalAppId,
                            ...logData,
                        });
                        casUpdateResult = await ipaapiClient.updateCoverage(
                            insuranceApp,
                            dataFieldsMap.
                            corrId.
                            logData
                        ];
                    } else if (lupdatePermissionsOnTermsSegment &&!updatePermissionsOnHealthSegment) {
                        casUpdateResult = await ipaapiClient.updatePermissions(
                            insuranceApp,
                            dataFieldsMap.
                            corrId.
                            logData
                        ];
                        updatesRequired = true;
                    }
                    I/ If no coverage change but an unpriced rider now exists (edit from Final Rates),
                    I/ recalculate rider premiums and sync billing
                    const riderProductCode = dataFieldsMap.get(dfi.RiderProductCode(0)?.value;
                    if (undefined === coverage && riderProductCode !=- undefined) {
                        try {
                            const quote = JSON.parse(insuranceApp.quoteJSON):
                            insuranceAppService.setRiderPremiumsFromQuote(
                                dataFieldsMap.
                                insuranceApp,
                                quote,
                                corrId,
                                logData
                            );
                        } catch (err) {
                            logger.error(`ERROR - Rider Premium recalc on Review: ${err.message}`, { error: err });
                        }
                        casUpdateResult = await ipaApiClient.updateBilling(
                            insuranceApp,
                            dataFieldsMap.
                            corrId.
                            logData
                        ];
                        updatesRequired = true;
                    }
                }
            } else if(
                currentSegment.segmentCode === 'SEGMENT-APPLICANT-CERTIFICATION' II
                currentSegment.segmentCode === 'SEGMENT-STATE-DISCLOSURES' II
                currentSegment.segmentCode === 'SEGMENT-VERIFY-DETAILS'
            ) {
                casUpdateResult = await ipaapiClient.updatePermissions(insuranceApp.dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-TERMS-AND-CONDITIONS') {
                casUpdateResult = await ipaApiClient.updateTermsAndConditions(
                    insuranceApp.
                    dataFieldsMap,
                    corrId,
                    logData
                );
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-FINAL-RATE') {
                if
                    dataFieldsMap.set(
                        dfi.ShowStoliquestions,
                        new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'false')
                    ); I/ if STOLI questions were already shown, hide them. if user reverts coverage to above 5Ok, user will use verify details segment instead.
                    dataFieldsMap.set(dfi.ShowVerifyDetails, new InsuranceAppDatavalue(dfi.ShowWerifyDetails, 'false');
                    dataFieldsMap.set(dfi.StoliQuestion1, new InsuranceAppDatavalue(dfi.Stoliquestion1, undefined):
                    dataFieldsMap.set(dfi.StoliQuestion2, new InsuranceAppDatavalue(dfi.StoliQuestion2, undefined):
                    dataFieldsMap.set(dfi.StoliQuestion3, new InsuranceAppDatavalue(dfi.StoliQuestion3, undefined):
                →else f
                    dataFieldsMap.set(dfi.ShowVerifyDetails, new InsuranceAppDatavalue(dfi.ShowWerifyDetails, 'true'):
                }
                I/ If a rider was added/changed, recalculate rider premiums and update billing total
                const hasRider = dataFieldsMap.get(dfi.RiderProductcode(0)?.value !==undefined;
                if (hasRider) {
                    try {
                        const quote = JSON.parse(insuranceApp.quoteJSON);
                        insuranceAppService.setRiderPremiumsFromQuote(
                            dataFieldsMap.
                            insuranceApp,
                            quote,
                            corrId.
                            logData
                        ];
                    ) catch (err) {
                        logger.error('ERROR - Parsing Quote for Rider Premium update: ${err.message}`, {
                            error: err,
                        });
                    }
                    casUpdateResult = await ipaApiClient.updateBilling(insuranceApp.dataFieldsMap, corrId, logData);
                    updatesRequired = true;
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-AUTHORIZATION') {
                const authSubmitResult = await authorizationSegmentSubmitHandling(
                    corrId,
                    res.
                    dataFieldsMap,
                    insuranceApp.
                    opName,
                    logData
                );
                if (isMicroserviceResponse(authSubmitResult)) {
                    return authSubmitResult;
                }
                if (authSubmitResult I=- undefined) {
                    submitAuthBanner = authSubmitResult;
                else{
                    I/ Update the three fields (RXConsent, eConsent, AuthorizationAgreement)
                    casUpdateResult = await updateAuthorizationSegment(insuranceApp.dataFieldsMap, corrId, logData);
                    updatesRequired = true;
                }
            }

            if (updateQuote) {
                await insuranceAppService.getQuoteForApp(corrId, dataFieldsMap, insuranceApp.logData);
            }

            if (casUpdateResult) {
                Il if an update call was made for the submitted segment
                if (appResultCode.RC_SUCCESS === casUpdateResult.appResultCode) {
                    I/ check if need to return 400 Bad Data with redirect settings
                    insuranceApp.resultCode = casUpdateResult.appResultCode;
                    redirectResult = checkCasAppStatuses(insuranceApp, dataFieldsMap, corrId, logData);
                    logger.info('Update CAS Redirect Result', {
                        redirectResult,
                        recordState: insuranceApp.recordState.
                        ...logData.
                    });
                else {
                    insuranceApp.resultCode = casUpdateResult.appResultCode;

                    if (casUpdateResult.appResult.redirect === true) {
                        redirectResult = casUpdateResult.appResult;
                    }

                    Il if resultCode is 500, general Bad Data, read current app from CAS and extract statuses
                    if (appResultCode.RC_BAD_DATA === casUpdateResult.appResultCode) {
                        logger.info('Read app from CAS to check statuses', {
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                            resultCode: insuranceApp.resultCode.
                            ...logData,
                        });
                        redirectResult = checkCasAppStatuses(insuranceApp, dataFieldsMap, corrId, logData);
                        logger.info('Read CAS App Redirect Result', {
                            redirectResult,
                            recordState: insuranceApp.recordState,
                            ...logData,
                        });
                    }

                    I/ save resultCode in insuranceApp record
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordState,
                        >>>>
                    );

                    I/ if no redirect from reading current CAS app, return the 400 Bad Data with banner settings
                    if (undefined =-- redirectResult) {
                        return responseBuilderWithAppResult.BadRequest(
                            res.
                            [casUpdateResult.apiError],
                            casUpdateResult.appResult
                        ];
                    }
                }
            }
        }

        const currUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
        if (prevUnderwritingStatus !== currUnderwritingStatus) {
            underwritingStatusChanged = true;
        }

        // update the "Progress" component to set the current segment to the next segment
        logger.info('${opName} InsuranceApp Progress: ${insuranceApp.progressJSON}', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator):
        let navigatorResponse: SegmentNavigatorResponse I SegmentNavigatorErrorResponse;

        updatesRequired = updatesRequired Il (navigationRequest.dataValues &&navigationRequest.dataValues.length > 0);

        II Workaround for errant Veracode rule
        const dfMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap):

        switch (navigationRequest.action) {
            case ACTION__JUMP_TO:
                navigatorResponse = await segmentNavigator.jumpTo(
                    navigationRequest.requestedSection.
                    navigationRequest.requestedSegment
                );
                break;
            case ACTION_FORWARD:
                navigatorResponse = await segmentNavigator.goToNext(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment,
                    dfMap.
                    updatesRequired
                );
                break;
            case ACTION_BACK:
                navigatorResponse = await segmentNavigator.goToPrevious(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment
                );
                break;
            case ACTION_SEEK_TO_END:
                navigatorResponse = await segmentNavigator.seekToEnd(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment,
                    dfMap.
                    updatesRequired
                );
                break;
            default:
        }

        if (isNavigatorErrorResponse(navigatorResponse)) {
            return responseBuilder.BadRequest(res, [
                new ApiError(navigatorResponse.errorCode, navigatorResponse.errorMessage),
            ]];
        }

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            navigatorResponse.traversalSequence,
            navigatorResponse.nextSegment.
            true,
            dataFieldsMap.
            segmentNavigator
        );

        let progressSet = false:
        if (navigationRequest.mode === MODE_SAVE) {
            insuranceApp.progress = newProgress;
            insuranceApp.progressJSON = jsonUtil.asJsonString(newProgress);
            progressSet = true;
        }

        const saveRequired: boolean = navigationRequest.mode ==- MODE_SAVE & updatesRequired;

        if (saveRequired) {
            const saveResult = await saveUpdates(requestContext, dataFieldsMap, req, res):
            if (isMicroserviceResponse(saveResult)) {
                return saveResult;
            }
        }

        Il determine if the segment should be read-only based on complete status and eligible segment codes
        const { nextSegment } = navigatorResponse;
        let readOnly = false;
        if (nextSegment) {
            if(
                nextSegment.isComplete &&
                READ_ONLY_ON_COMPLETE_SEGMENTS.includes(nextSegment.segmentCode as ReadOnlySegmentCode)
            ) {
                readOnly = true;
            }
            nextSegment.readOnly = readOnly;
        }

        let voiceSignatureStatusUpdatedFromQuery = false;

        if (redirectResult) {
            return responseBuilderWithAppResult.BadRequest(res, [], redirectResult);
        }
        I/ Run completeness check unconditionally for SEGMENT-VOICE-SIGNATURE so that
        Il clicking "Save and Continue" without any field changes is still blocked when
        Il no completed voice recording has been received for the active session.
        const isVoiceSignatureSegment = currentSegment.segmentCode === 'SEGMENT-VOICE-SIGNATURE';
        if (updatesRequired Il isVoiceSignatureSegment) {
            if (isVoiceSignatureSegment) {
                const voicesignatureId = '${dataFieldsMap.get(dfi.VoicesSignatureID)?.value ??*"}`.trim();
                const callbackStatus ="${dataFieldsMap.get(dfi.VoiceSignatureCallbackStatus)?.value ?? '"}'.trim();
                const authStatus = '${dataFieldsMap.get(dfi.VoiceSignatureStatus)?.value ??*"}`.trim();
                const hasCompletedVoiceRecording =
                    callbackStatus ==- VoiceSessionEventType.VoiceRecordingCOmplete Il
                    callbackStatus ==- VoiceSessionEventType.DocumentSignaturesCOmplete Il
                    authStatus === VoiceSessionEventType.VoiceRecordingComplete Il
                    authStatus === VoiceSessionEventType.DocumentSignaturesComplete;

                I/ If a voice session exists but callback/auth status isn't complete yet,
                I/ query voice API once to pull latest status before blocking navigation.
                if (voiceSignatureId.length > 0 && IhasCompletedVoiceRecording) {
                    I/ Retry logic: attempt to get voice session status with one retry on failure
                    let retryCount = O;
                    const maxRetries = 1;
                    let voiceSessionSuccess = false;

                    I/ eslint-disable-next-line no-await-in-loop
                    while (retryCount <= maxRetries && IvoiceSessionSuccess) {
                        try {
                            logger.info(
                                `INFO - updateInsuranceApp - Querying voice session API for completeness check (attempt ${retryCcount + 1)',
                                {
                                    correlationId: corrId,
                                    voiceSignatureId.
                                    retryCount,
                                    ...logData,
                                }
                            );

                            // eslint-disable-next-line no-await-in-loop
                            const voiceSessionResp: any = await ipaApiClient.getVoiceSession(
                                insuranceApp,
                                dataFieldsMap.
                                corrId,
                                logData
                            );
                            const voiceSessionPayload = voiceSessionResp?.payload ??voiceSessionResp;
                            const voiceSessionStatus = '${voiceSessionPayload?.status ??*"}".toUpperCase();
                            const voiceSessionSubstatus = '${voiceSessionPayload?.substatus ??*"}".toUpperCase();

                            logger.info('INFO - updateInsuranceApp - Voice session API responsereceived',{
                                correlationId: corrId,
                                voiceSignatureId,
                                voiceSessionStatus,
                                voiceSessionSubstatus,
                                retryCount,
                                ...logData,
                            });

                            if (isVoiceSessionRecordingComplete(voiceSessionStatus, voiceSessionSubstatus)) {
                                dataFieldsMap.set(
                                    dfi.VoiceSignatureCallbackStatus,
                                    new InsuranceAppDataValue(
                                        dfi.VoiceSignatureCallbackStatus,
                                        VoiceSessionEventType.VoiceRecordingComplete
                                    )
                                );
                                dfMap.set(
                                    dfi.VoiceSignatureCallbackStatus,
                                    new InsuranceAppDataValue(
                                        dfi.VoiceSignatureCallbackStatus,
                                        VoiceSessionEventType.VoiceRecordingComplete
                                    )
                                );
                                voiceSignatureStatusUpdatedFromQuery = true;
                                logger.info(
                                    'INFO - updateInsuranceApp - Voice recording confirmed complete via API query',
                                    {
                                        correlationId: corrId.
                                        voiceSignatureId,
                                        voiceSessionStatus,
                                        voiceSessionSubstatus,
                                        retryCount,
                                        ...logData,
                                    }
                                );
                            }
                            voiceSessionSuccess = true; // Don't retry if we got a valid
                        → catch (voicesessionErr) {
                            retryCount++;
                            logger.warn(
                                "WARN - updateInsuranceApp - Failed to refresh voice session status (attempt $(retrycount)",
                                {
                                    correlationId: corrId,
                                    error: voiceSessionErr?.message,
                                    retryCount,
                                    willRetry: retryCount <= maxRetries,
                                    ...logData,
                                }
                            );

                            // Wait 2 seconds before retrying
                            if (retryCount <= maxRetries) {
                                I/ eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                                await new Promise((resolve) => {
                                    setTimeout(resolve, 2000);
                                }];
                            }
                        }
                    }
                }
            }

            const customCompleteness = customCompletenessEvaluator.segmentIsComplete(
                requestContext,
                currentSegment.segmentJsonObj.
                dfMap
            );
            if (IcustomCompleteness.isComplete && customCompleteness.appResult) {
                return responseBuilderWithAppResult.BadRequest(res, [], customCompleteness.appResult);
            }
        }

        // The voice session API check happens after the first save point above.
        I/ Persist callback status updates discovered here so DB reflects completion immediately.
        if (navigationRequest.mode === MODE_SAVE & voiceSignatureStatusUpdatedFromQuery) {
            const postQuerySaveResult = await saveUpdates(requestContext, dataFieldsMap, req,
            if (isMicroserviceResponse(postQuerySaveResult)) {
                return postQuerySaveResult;
            }
        }

        if (IprogressSet) {
            I/ set the new progress object AFTER saving the insurance app record if mode is NOT"save"
            insuranceApp.progress = newProgress;
            insuranceApp.progressJSON = jsonUtil.asJsonString(newProgress);
        }

        I/ Handle authorization segment BEFORE building the response so access code/number are populated
        let authBanner: BannerNotification I undefined;
        if (navigatorResponse.nextSegment?.segmentCode ==- 'SEGMENT-AUTHORIZATION') {
            const authSegmentResult = await authorizationSegmentHandling(
                requestContext,
                req,
                res,
                corrId,
                dataFieldsMap,
                insuranceApp,
                logData
            );
            if (isMicroserviceResponse(authSegmentResult)) {
                return authSegmentResult;
            }
            if (authSegmentResult !== undefined) {
                authBanner = authSegmentResult;
            }
        }

        Il build response that includes the current segment and any completed segments
        const respBody = await buildResponseFromInsuranceApp(
            requestContext,
            navigatorResponse,
            dataFieldsMap.
            underwritingStatusChanged
        );

        if (authBanner I=- undefined) {
            respBody.externalApp.banners?.push(authBanner);
        }

        if (submitAuthBanner !=- undefined) {
            respBody.externalApp.banners? push(submitAuthBanner):
        }

        return responseBuilder.Ok(res, await decryptNavigationRequestResponse(corrId, requestContext.jwt, respBody);
    } catch (err) {
        if (err.message?.toLowerCase()?.includes('converting data')) {
            logger.warn("WARN - ${opName} Error: ${err.message}", {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            }];
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)]);
        }
        if (err.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn("WARN - ${opName} Error: ${err.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            }];
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)1);
        }
        logger.error('ERROR - ${opName} Error: ${err.message}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_UPDATE_APP_SEGMENT_DATA',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to read an insurance application. AA applications will NOT have a
 * session token generated for them and can only be read by agents from the same
 * organization (checked via partner contract number in application data
 * fields), while DTC applications require a session token that must match the
 * one stored on the application record.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 * @returns
 */
export const readInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    let insuranceAppId = logData.insuranceAppId as string;
    const redirectId = logData.redirectId as string:
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'TruStage';

    try {
        logData = {
            ...logData,
        };

        if (redirectId I== undefined) {
            const captcha = await checkCaptcha(corrId, req, res, appExperience, CaptchaAction.READ, undefined, logData);
            if (isMicroserviceResponse(captcha)) {
                return captcha;
            }
        }

        const insuranceAppResult = await getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            false,
            logData,
            undefined,
            redirectId
        );
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult;
        }
        if (!insuranceAppId) {
            insuranceAppId = insuranceAppResult.insuranceAppId;
        }
        const insuranceApp = insuranceAppResult;

        I/ validate session or agent authentication and authorization to access this application
        const authValidation = validateSessionAuthentication(
            appExperience,
            insuranceApp,
            logData,
            opName,
            res,
            undefined === redirectId // only validate session authentication for non-redirect reads, as redirect flow does not include session token
        );
        if (authValidation) {
            return authValidation;
        }

        if (insuranceAppUtils.isAppExpired(insuranceApp)) {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp."Expired', user);
            return responseBuilder.NotFound(res);
        }

        const insuranceFormId = insuranceApp.insuranceForm.formId;
        const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
        logger.debug('Read ${insuranceApp.segments.length} segments from database`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        Il parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData):
        logger.debug('Inflated segments', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        I/ build a map of the existing insurance application data fields
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        logger.debug('DataFieldsMap built from InsuranceApp', {
            correlationId: corrId,
            dataFieldsMapSize: dataFieldsMap.size,
            hasApplicationExperienceField: dataFieldsMap.has(dfi.ApplicationExperience),
            applicationExperienceValue: dataFieldsMap.get(dfi.ApplicationExperience)?.value,
            insuranceAppDataValuesLength: insuranceApp.insuranceAppDataValues?.length,
        });

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        const lifeAppStatus = insuranceApp.externalAppStatus.toLocaleLowerCase():
        const lifeAppSubStatus = insuranceApp.externalAppSubStatus.toLocaleLowerCase():
        const prevResultCode = insuranceApp.resultCode;
        const prevRecordState = insuranceApp.recordState;
        const prevUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
        const prevBillingStatus = insuranceApp.externalBillingStatus;
        const prevInsuredStatus = insuranceApp.externalInsuredStatus;

        logger.debug('application status', {
            lifeAppStatus,
            lifeAppSubStatus,
            lifeAppId: insuranceApp.externalAppId,
            ...logData,
        });
        if(
            lifeAppStatus === 'inprogress' Il
            lifeAppStatus === 'pending' Il
            lifeAppSubStatus === 'inprogress' Il
            lifeAppSubStatus === 'pending' Il
            lifeAppSubStatus === 'approved*
        ) {
            logger.info('Reading latest application settings from CAS', {
                lifeAppStatus,
                lifeAppSubStatus.
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                ...logData,
            }];
            I/ read app from CAS to see if status has changed
            await ipaApiClient.readCurrentCasApp(insuranceApp, dataFieldsMap, corrId, logData);
        }

        const redirectResult = checkCasAppStatuses(insuranceApp, dataFieldsMap, corrId,
        if (undefined !=- redirectResult?.code) {
            insuranceApp.resultCode = redirectResult.code;
        } else if (insuranceApp.externalAppStatus?.toLowerCase() === 'approved') {
            insuranceApp.resultCode = appResultCode.RC_SUCCESS;
            insuranceApp.recordState = APP_STATE_SUCCESS;
        } else if (insuranceApp.externalAppStatus?.toLowerCase() === 'pending') {
            insuranceApp.resultCode = appResultCode.RC_PENDING;
            insuranceApp.recordState = APP_STATE_PENDING;
        }

        const currUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
        const currBillingStatus = insuranceApp.externalBillingStatus;
        const currInsuredStatus = insuranceApp.externalInsuredStatus;

        const externalStatusChanged =
            lifeAppStatus !== insuranceApp.externalAppStatus.toLocaleLowerCase() Il
            lifeAppSubStatus !== insuranceApp.externalAppSubStatus.toLocaleLowerCase() Il
            prevUnderwritingStatus !== currUnderwritingStatus Il
            prevInsuredStatus !=- currInsuredStatus Il
            prevBillingStatus I=- currBillingStatus;

        // if status changed, save changes in database
        if (externalStatusChanged) {
            insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

            logger.info('Saving new application statuses from CAS', {
                prevStatus: lifeAppStatus.
                currStatus: insuranceApp.externalAppStatus,
                prevSubStatus: lifeAppSubStatus,
                currSubStatus: insuranceApp.externalAppSubStatus,
                prevUnderwritingStatus,
                currUnderwritingStatus,
                prevBillingStatus,
                currBillingStatus,
                prevInsuredStatus,
                currInsuredStatus,
                prevResultCode,
                currResultCode: insuranceApp.resultCode,
                prevRecordState,
                currRecordState: insuranceApp.recordState,
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                ...logData,
            }];
            await insuranceAppRepo.updateInsuranceAppFromLifeAsync(corrId, schema, insuranceApp):
        }

        if (redirectResult) {
            return responseBuilderWithAppResult.BadRequest(res, [], redirectResult);
        }

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId.
            jwt: getJwt(req),
            contractNumber: getContractNumberFromJwt().
            originalDataFields: undefined,
            schema,
        };

        Il log enough details about the request to fully reproduce it for diagnostic purposes
        logDiagnosticDetails(requestContext):

        insuranceAppControllerUtils.inflateProgress(corrId, insuranceApp):
        const { currentSection } = insuranceApp.progress;
        const { currentSegment } = insuranceApp.progress;

        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navigatorResponse: SegmentNavigatorResponse I SegmentNavigatorErrorResponse =
            segmentNavigator.getNavSettingsForCurrentSegment(currentSection, currentSegment);

        if (isNavigatorErrorResponse(navigatorResponse)) {
            return responseBuilder.BadRequest(res, [
                new ApiError(navigatorResponse.errorCode, navigatorResponse.errorMessage),
            ]];
        }

        const storedAppExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value;
        const actualAppExperience = storedAppExperience ?? appExperience;
        let resumeVoiceDecision: VoiceSignatureResumeDecision I undefined;
        let voiceOverrideApplied = false;
        if (actualAppExperience === AppExperience.AGENT_ASSISTED) {
            resumeVoiceDecision = evaluateVoiceSignatureResumeDecision(
                appExperience,
                redirectId,
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            );

            if(
                shouldApplyVoiceSignatureOverride(
                    resumeVoiceDecision,
                    insuranceApp.recordState,
                    insuranceApp.
                    corrId,
                    logData
                )
            ) {
                const voiceSignatureSegment = findVoiceSignatureSegment(insuranceApp, corrId.logData);
                if (voiceSignatureSegment) {
                    voiceOverrideApplied = overrideWithVoiceSignatureSegment(
                        navigatorResponse.
                        voiceSignatureSegment.
                        corrId,
                        logData
                    );
                }
            }
        }

        I/ Update progress first so that if saveUpdates is called (e.g. via handleVoiceSessionForOverride
        I/ or the explicit save below), the DB reflects the voice sig position - not the stale prior segment.
        I/ This ensures page refreshes naturally return the voice sig segment via normal progress-based navigation.
        const allowUpdates = true;
        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            navigatorResponse.traversalSequence,
            navigatorResponse.nextSegment.
            allowUpdates,
            dataFieldsMap.
            segmentNavigator
        );
        insuranceApp.progress = newProgress;
        insuranceApp.progressJSON = JSON.stringify(newProgress);

        if (voiceOverrideApplied) {
            const regenerateVoiceSessionId = resumeVoiceDecision?.regenerateVoiceSessionId ??false;
            const voiceSessionOverrideResult = await handleVoiceSessionForOverride(
                regenerateVoiceSessionId,
                dataFieldsMap,
                insuranceApp,
                requestContext,
                corrId,
                logData,
                ( req, res)
            );
            if (isMicroserviceResponse(voiceSessionOverrideResult)) {
                return voiceSessionOverrideResult;
            }
            I/ For complete recordings (no session regeneration), handleVoiceSessionForOverride
            I/ so explicitly persist the updated voice-sig progress position to the database here.
            if (!regenerateVoiceSessionId) {
                const saveResult = await saveUpdates(requestContext, dataFieldsMap, req, res):
                if (isMicroserviceResponse(saveResult)) {
                    return saveResult;
                }
            }
        }

        I/ Handle authorization segment BEFORE building the response so access code/number are populated
        let authBanner: BannerNotification I undefined;
        if (navigatorResponse.nextSegment?.segmentCode ==- 'SEGMENT-AUTHORIZATION') {
            const authSegmentResult = await authorizationSegmentHandling(
                requestContext,
                req,
                res,
                corrId,
                dataFieldsMap,
                insuranceApp,
                logData
            );
            if (isMicroserviceResponse(authSegmentResult)) {
                return authSegmentResult;
            }
            if (authSegmentResult !== undefined) {
                authBanner = authSegmentResult;
            }
        }

        I/ build response that includes the current segment
        const respBody = await buildResponseFromInsuranceApp(requestContext, navigatorResponse, dataFieldsMap, false);

        if (authBanner I== undefined) {
            respBody.externalApp.banners?.push(authBanner);
        }

        setFirstSectionAndSegmentNumbers(respBody);

        return responseBuilder.Ok(res, await decryptNavigationRequestResponse(corrId, requestContext.jwt, respBody);
    } catch (err) {
        if (err.message?.toLowerCase()?.includes('converting data')) {
            logger.warn("WARN - ${opName} Error: ${err.message}", {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            }];
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)]);
        }
        if (err.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn("WARN - ${opName} Error: ${err.message}", {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            }];
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)]);
        }
        logger.error('ERROR - ${opName} Error: ${err.message}", {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_READ_APP',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to read the quote from an insurance application. AA applications
 * will NOT have a session token generated for them and can only be read by
 * agents from the same organization (checked via partner contract number in
 * application data fields), while DTC applications require a session token that
 * must match the one stored on the application record.
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 * @returns
 */
export const readInsuranceAppQuote = async (
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'TruStage';

    try {
        logData = {
            ...logData,
        };

        I/ if Insurance App does not exist, return 404 Not Found
        const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, false, logData):
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        I/ validate session or agent authentication and authorization to access this application
        const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation) {
            return authValidation;
        }

        let quote: any:
        if (undefined I== insuranceApp.quoteJSON) {
            quote = JSON.parse(insuranceApp.quoteJSON);
        }

        I/ build a map of the existing insurance application data fields
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        const maxCoverageDF = dataFieldsMap.get(dfi.LifeInsuranceProductMaxCoverage);
        const minCoverageDF = dataFieldsMap.get(dfi.LifeInsuranceProductMinCoverage);

        const response = {
            appId: insuranceAppId,
            maximumApplicationCoverage: maxCoverageDF?.value,
            minimumApplicationCoverage: minCoverageDF?.value,
            quote,
        };

        return responseBuilder.Ok(res, response);
    } catch (err) {
        logger.error('ERROR - getInsuranceAppQuote Error: ${err.message}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode:''ERR_GET_APP_QUOTE',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to read the summary information for an insurance application. AA
 * applications will NOT have a session token generated for them and can only be
 * read by agents from the same organization (checked via partner contract
 * number in application data fields), while DTC applications require a session
 * token that must match the one stored on the application record.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 * @returns
 */
export const readInsuranceAppSummary = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    let underwritingStatusChanged = false;

    try {
        I/ if Insurance App does not exist, return 404 Not Found
        const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, false, logData):
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        I/ validate session or agent authentication and authorization to access this application
        const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation) {
            return authValidation;
        }

        Il verify that the insurance application has not expired due to inactivity, otherwise return 404 Not Found
        if (insuranceAppUtils.isAppExpired(insuranceApp)) {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp."Expired', *");
            return responseBuilder.NotFound(res);
        }

        I/ build a map of the existing insurance application data fields
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        I/ validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        const lifeAppStatus = insuranceApp.externalAppStatus.toLocaleLowerCase():
        const lifeAppSubStatus = insuranceApp.externalAppSubStatus.toLocaleLowerCase():
        const prevResultCode = insuranceApp.resultCode;
        const prevRecordState = insuranceApp.recordState;
        const prevUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
        const prevBillingStatus = insuranceApp.externalBillingStatus;
        const prevInsuredStatus = insuranceApp.externalInsuredStatus;

        logger.debug('application status', {
            lifeAppStatus,
            lifeAppSubStatus,
            lifeAppId: insuranceApp.externalAppId,
             ...logData,
        });

        if (prevRecordState === APP_STATE_RATE_LIMIT_REACHED) {
            insuranceApp.resultCode = appResultCode.RC_MAX_BILL_VERIFY;
            insuranceApp.recordState = APP_STATE_RATE_LIMIT_REACHED;
        } else if (
            lifeAppStatus === 'inprogress' Il
            lifeAppStatus === 'pending' Il
            lifeAppSubStatus === 'inprogress' Il
            lifeAppSubStatus === 'pending' Il
            lifeAppSubStatus === 'approved*
        ) {
            logger.info('Reading latest application settings from CAS', {
                lifeAppStatus,
                lifeAppSubStatus.
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                ...logData,
            }];
            I/ read app from CAS to see if status has changed
            await ipaApiClient.readCurrentCasApp(insuranceApp, dataFieldsMap, corrId, logData);
            Il determine the result code
            const redirectResult = checkCasAppStatuses(insuranceApp, dataFieldsMap, corrId, 1ogData);
            if (undefined I== redirectResult?.code) {
                insuranceApp.resultCode = redirectResult.code;
            } else if (insuranceApp.externalAppStatus?.toLowerCase() === 'approved') {
                insuranceApp.resultCode = appResultCode.RC_SUCCESS;
                insuranceApp.recordState = APP_STATE_SUCCESS;
            } else if (insuranceApp.externalAppStatus?.toLowerCase() === 'pending') {
                insuranceApp.resultCode = appResultCode.RC_PENDING;
                insuranceApp.recordState = APP_STATE_PENDING;
            }

            const currUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
            const currBillingStatus = insuranceApp.externalBillingStatus;
            const currInsuredStatus = insuranceApp.externalInsuredStatus;
            if (prevUnderwritingStatus !== currUnderwritingStatus) {
                underwritingStatusChanged = true;
            }

            const externalStatusChanged =
                lifeAppStatus I== insuranceApp.externalAppStatus.toLocaleLowerCase() Il
                lifeAppSubStatus !== insuranceApp.externalAppSubStatus.toLocaleLowerCase() Il
                prevUnderwritingStatus I== currUnderwritingStatus Il
                prevInsuredStatus !=- currInsuredStatus Il
                prevBillingStatus !=- currBillingStatus;

            I/ if status changed, save changes in database
            if (externalStatusChanged) {
                insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(
                    corrId,
                    insuranceApp.
                    dataFieldsMap
                );
                logger.info('Saving new application statuses from CAS', {
                    prevStatus: lifeAppStatus.
                    currStatus: insuranceApp.externalAppStatus,
                    prevSubStatus: lifeAppSubStatus,
                    currSubStatus: insuranceApp.externalAppSubStatus,
                    prevUnderwritingStatus,
                    currUnderwritingStatus,
                    prevBillingStatus,
                    currBillingStatus,
                    prevInsuredStatus,
                    currInsuredStatus,
                    prevResultCode,
                    currResultCode: insuranceApp.resultCode,
                    prevRecordState,
                    currRecordState: insuranceApp.recordState,
                    appId: insuranceApp.insuranceAppId.
                    lifeAppId: insuranceApp.externalAppId,
                    ...logData,
                });
                await insuranceAppRepo.updateInsuranceAppFromLifeAsync(corrId, schema, insuranceApp):
            }
        }

        I/ if application still contains any sensitive payment data, clear it
        if(
            undefined I== dataFieldsMap.get(dfi.EncryptedBillingAccountNumber) Il
            undefined I== dataFieldsMap.get(dfi.CreditCardPaymentEncryptedReferenceNumber)
        ) {
            try {
                logger.info('NOTE - Clearing sensitive fields from application', {
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId: insuranceApp.externalAppId,
                     ...logData,
                });
                dataFieldsMap.delete(dfi.EnteredBillingAccountNumber);
                dataFieldsMap.delete(dfi.EncryptedBillingAccountNumber):
                dataFieldsMap.delete(dfi.CreditCardPaymentTokenId);
                dataFieldsMap.delete(dfi.CreditCardPaymentCustomerReferenceNumber):
                dataFieldsMap.delete(dfi.CreditCardPaymentEncryptedReferenceNumber);
                insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(
                    corrId,
                    insuranceApp.
                    dataFieldsMap
                );
                const now = insuranceAppUtils.makeSubmittedDate():
                const user = getUserFromJwt(); // if available/provided
                await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now);
            } catch (updateError) {
                logger.error('ERROR - Clearing sensitive fields from application: ${updateError.message}', {
                    appId: insuranceApp.insuranceAppId.
                    lifeAppId: insuranceApp.externalAppId,
                    error: updateError,
                    ...logData,
                });
            }
        }

        const resp = {
            appId: insuranceApp.insuranceAppId,
            coreProductId: insuranceApp.coreProduct.productId.
            coreProductName: insuranceApp.coreProduct.name,
            coreProductType: insuranceApp.coreProduct.type,
            coreProductSubType: insuranceApp.coreProduct.subtype,
            coreProductSpecificationJSON: insuranceApp.coreProductSpecificationJSON.
            coreProductImageUrl: dataFieldsMap.get(dfi.CoreProductMediaUrl)?.value,
            formTemplateType: insuranceApp.insuranceForm.formTemplateType,
        } as any;

        // append External Application information to all responses
        insuranceAppControllerUtils.addExternalAppInfo(
            corrId,
            resp,
            dataFieldsMap.
            insuranceApp,
            underwritingStatusChanged
        );
        insuranceAppControllerUtils.addGoogleAnalyticsData(corrId, resp, dataFieldsMap, insuranceApp):

        resp.externalApp.emailAddress = dataFieldsMap.get(dfi.ApplicantEmail)?.value;
        resp.externalApp.phoneNumber = dataFieldsMap.get(dfi.ApplicantPhoneHome)?.value;
        resp.sessionId = insuranceApp.sessionToken;
        resp.recordState = insuranceApp.recordState;
        resp.resultCode = insuranceApp.resultCode;

        if (undefined === resp.resultCode) {
            if (APP_STATE_SUBMITTED === insuranceApp.recordState) {
                if (insuranceApp.externalAppStatus?.toLowerCase() === 'approved') {
                    resp.resultCode = appResultCode.RC_SUCCESS;
                } else if (insuranceApp.externalAppStatus?.toLowerCase() === 'pending') {
                    resp.resultCode = appResultCode.RC_PENDING;
                }
            }
        }

        return responseBuilder.Ok(res, resp):
    } catch (err) {
        logger.error('ERROR - ${opName}: ${err.message}", {
            correlationId: corrId,
            insuranceAppId,
            errorCode: 'ERR_READ_APP_SUMMARY',
            error: err,
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to 'submit' an insurance application. AA applications will NOT
 * have a session token generated for them and can only be read by agents from
 * the same organization (checked via partner contract number in application
 * data fields), while DTC applications require a session token that must match
 * the one stored on the application record.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @param logData
 * @returns
 */
export const submitInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'TruStage';
    const jwt = getJwt(req):

    try {
        I/ if Insurance App does not exist, return 404 Not Found
        const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId,
            {}
        );

        if (!insuranceApp) {
            logger.warn('${opName} - could not find insurance app in db', logData):
            return responseBuilder.NotFound(res);
        }

        I/ validate session or agent authentication and authorization to submit this application
        const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation) {
            return authValidation;
        }

        Il verify that the insurance application has not expired due to inactivity, otherwise return 404 Not Found
        if (insuranceAppUtils.isAppExpired(insuranceApp)) {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp."Expired', user);
            return responseBuilder.NotFound(res);
        }

        const captcha = await checkCaptcha(
            corrId,
            req,
            res,
            appExperience,
            CaptchaAction.SUBMIT.
            insuranceApp,
            logData
        );
        if (isMicroserviceResponse(captcha)) {
            return captcha;
        }

        I/ if Insurance App is not complete, return 400 Bad Data
        if (!insuranceApp.complete) {
            logger.warn(
                "WARN - Cannot submit Insurance Application ${insuranceAppId}, complete:${insuranceApp.complete}",
                {
                    correlationId: corrId,
                    actorId: user,
                    tenantId,
                    schema,
                    insuranceAppId,
                }
            );
            I/ 400 Bad Request - The specified Insurance Application is not complete.
            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application not complete for submission');
            appResult.setBanner(bannerType.ERROR, true, 'Incomplete', 'The application is not yet complete.'):
            return responseBuilderWithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                        'ERR_APPLICATION_INCOMPLETE'.
                        'The Insurance Application specified is not marked complete',
                        'insuranceAppId'
                    ),
                ],
                appResult
            );
        }

        I/ if Insurance App not "In Progress" or "Started", return 400 Bad Data
        if (APP_STATE_IN_PROGRESS I== insuranceApp.recordState && APP_STATE_STARTED !==insuranceApp.recordState) {
            logger.warn(
                `${opName} - Cannot submit Insurance Application ${insuranceAppId}, state: ${insuranceApp.recordState}, submitted:${insuranceApp.submittedDate}',
                { correlationId: corrId, actorId: user, tenantId, schema, insuranceAppId }
            );
            I/ 400 Bad Request - The specified Insurance Application in no longer inprogress.
            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application no longer In Progress'):
            appResult.setBanner(
                bannerType.ERROR.
                true,
                'Application Timeout',
                'This application is no longer accessible. Please start a new application.'
            );
            return responseBuilderWithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                        'ERR_CANNOT_SUBMIT_APPLICATION',
                        "The Insurance Application specified is not in a 'In Progress' state.allowing it to be submitted",
                         'insuranceAppId'
                    ),
                ],
                appResult
            );
        }

        Il capture the current IP, since we are signing the application.
        Il Yes, this will overwrite the IP that we collected at the start
        Il of the application. This is intended. The start collection is
        I/ used for bad actor, this is used forever as part of our signing
        II process.
        const { ipAddress, encryptedIpAddress } = await getIPAddress(corrId, req);
        logger.info('INFO - Submitting the Encrypted IP address and sending it to CAS unencrypted.');
        insuranceApp.ipAddress = ipAddress;
        insuranceApp.encryptedIpAddress = encryptedIpAddress;

        // inflate progress component and make sure all items marked complete, and timestamped
        if (insuranceAppControllerUtils.inflateProgress(corrId, insuranceApp)) {
            insuranceApp.progress.progressItemList.forEach((progItem) => {
                progItem.completeTimestamp ??= moment(new Date().format(TIMESTAMP_FORMAT);
                progItem.isComplete = true;
            }];
            insuranceApp.progressJSON = jsonUtil.asJsonString(insuranceApp.progress);
        }

        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        I/ mark insurance app submitted, set submitCount to 1 and save timestamp
        const now = insuranceAppUtils.makeSubmittedDate();
        insuranceApp.submittedDate = now;
        insuranceApp.submitCount = 1;
        insuranceApp.recordState = APP_STATE_SUBMITTED;

        I/ if Submit request includes any dataFieldValues, add them to the application
        if (req.body?.dataFieldValues && Array.isArray(req.body?.dataFieldValues)) {
            const dataFieldValues = req.body?.dataFieldValues;
            dataFieldValues.forEach((dataFieldValue) => {
                if (dataFieldValue.fieldCode) {
                    dataFieldsMap.set(dataFieldValue.fieldCode, dataFieldValue);
                }
            }];
        } else if (req.body?.dataFieldValues && IArray.isArray(req.body?.dataFieldValues)) {
            logger.warn("WARN - ${opName} invalid dataFieldValues found in request body', {
                correlationId: corrId,
            }];
        }

        Il make sure "User Agreement" field has been set in the CAS application before trying to "submit" the application with CAS
        try {
            I/ update agreement authorization and consent
            let casUpdateResult = await ipaApiClient.updateApplicantSignedTimestamp(
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            );
            if (appResultCode.RC_SUCCESS I== casUpdateResult.appResultCode) {
                insuranceApp.resultCode = casUpdateResult.appResultCode;
                I/ save resultCode in insuranceApp record
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordState,
                    >>>>
                );
                I/ return 400 Bad Data with banner settings
                return responseBuilderWithAppResult.BadRequest(
                    res.
                    [casUpdateResult.apiError],
                    casUpdateResult.appResult
                );
            }

            I/ send "submit" request to Life systems via IPA
            casUpdateResult = await ipaapiClient.submitApplication(insuranceApp, dataFieldsMap, corrId, logData);
            insuranceApp.resultCode = casUpdateResult.appResultCode;
            if (appResultCode.RC_SUCCESS === casUpdateResult.appResultCode) {
                insuranceApp.recordState = APP_STATE_SUCCESS;
            } else if (appResultCode.RC_PENDING === casUpdateResult.appResultCode) {
                insuranceApp.recordState = APP_STATE_PENDING;
            else{
                I/ save resultCode in insuranceApp record
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordState,
                    >>>>
                );
                I/ return 400 Bad Data with banner settings
                return responseBuilderWithAppResult.BadRequest(
                    res.
                    [casUpdateResult.apiError],
                    casUpdateResult.appResult
                );
            }
            logger.debug('Insurance App Stats:', {
                correlationId: corrId,
                resultCode: insuranceApp.resultCode,
                recordState: insuranceApp.recordState,
            }];

            I/ check if need to return 400 Bad Data with redirect settings
            const redirectResult = checkCasAppStatuses(insuranceApp, dataFieldsMap, corrId, logData);
            if (redirectResult) {
                logger.debug('Submit Redirect Result Code', {
                    correlationId: corrId.
                    recordState: insuranceApp.recordState,
                    redirectResult.
                });
                return responseBuilderWithAppResult.BadRequest(res, [], redirectResult);
            }
        } catch ((updateLifeError){
            logger.error(`ERROR - Updating Life Systems: ${updateLifeError.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                error: updateLifeError,
            }];

            return responseBuilder.InternalServerError(res);
        }

        I/ clear any sensitive payment fields from our version of the application, now that theapplication has been successfully submitted to CAsS
        dataFieldsMap.delete(dfi.EnteredBillingAccountNumber);
        dataFieldsMap.delete(dfi.EncryptedBillingAccountNumber);
        dataFieldsMap.delete(dfi.CreditCardPaymentTokenId);
        dataFieldsMap.delete(dfi.CreditCardPaymentCustomerReferenceNumber);
        dataFieldsMap.delete(dfi.CreditCardPaymentEncryptedReferenceNumber);
        insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

        logger.debug('Save submitted Insurance App', { correlationId: corrId, insuranceApp });
        const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now):
        if (cnt I== 1) {
            logger.error(`ERROR - ${opName}: Cannot update Insurance Application submittedDate and recordState', {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceAppId,
            }];
            return responseBuilder.InternalServerError(res);
        }

        I/ build response (don't include "progress" or any segment data, do include decrypted lastFourSSN)
        const respBody = await insuranceAppControllerUtils.buildResponseFromInsuranceApp(
            corrId,
            insuranceApp,
            null, II sectionNumber
            null, 1I segmentNumber
            null, II segmentCode
            null, I/ dataFieldsMap
            false, // includeAllVisited
            true, II isConsumer
            false II underwritingStatusChanged
        );
        Il attach an AppResult structure to the Submit 200 response to indicate the resultCode.and redirect to Summary Page.
        logger.debug('Insurance App Stats:', {
            correlationId: corrId,
            resultCode: insuranceApp.resultCode,
            recordState: insuranceApp.recordState,
        });
        const appResult = new AppResult(insuranceApp.resultCode, 'Application Submitted'):
        appResult.redirect = true;
        appResult.redirectUrl = dataFieldsMap.get(dfi.StartAppUrlSuccessRedirect)?.value; //set the Success override redirect URL, if set for the application
        respBody.appResult = appResult;

        logger.debug('Submit App Response:', { correlationId: corrId, respBody });
        return responseBuilder.Ok(res, await decryptInsuranceAppResponse(corrId, jwt, respBody);
    } catch (err) {
        logger.error('ERROR - ${opName}: ${err?.message ? err.message : err}', {
            correlationId: corrId,
            actorId: user,
            tenantId.
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_SUBMIT_APP',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to 'cancel' an insurance application. AA applications will NOT
 * have a session token generated for them and can only be read by agents from
 * the same organization (checked via partner contract number in application
 * data fields), while DTC applications require a session token that must match
 * the one stored on the application record.
 * @param req
 * @param res
 * @param appExperience
 * @param opName
 * @returns
 */
export const cancelInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'TruStage';
    const jwt = getJwt(req):
    const reason = req.query.reason as string;

    logData.reason = reason;

    try {
        Il if Insurance App does not exist for the specified consumer, in the tenant in the JWT, return 404
        const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId,
            {}
        );

        if (!insuranceApp) {
            logger.warn('${opName} - could not find insurance app in db', logData):
            return responseBuilder.NotFound(res);
        }

        I/ validate session or agent authentication and authorization to cancel this application
        const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation) {
            return authValidation;
        }

        if (insuranceAppUtils.isAppExpired(insuranceApp)) {
            await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp."Expired', user);
            return responseBuilder.NotFound(res);
        }

        I/ if Insurance App not 'In Progress' or 'Started', return 400
        if (APP_STATE_IN_PROGRESS I== insuranceApp.recordState && APP_STATE_STARTED !==insuranceApp.recordState) {
            logger.warn(
                `${opName} - Cannot cancel Insurance Application ${insuranceAppId}, state: ${insuranceApp.recordState}, submitted:${insuranceApp.submittedDate}',
                { correlationId: corrId, actorId: user, tenantId, schema, insuranceAppId }
            );
            I/ 400 Bad Request - The specified Insurance Application in no longer inprogress.
            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application no longer In Progress'):
            appResult.setBanner(
                bannerType.ERROR.
                true,
                'Application Timeout',
                'This application is no longer accessible.'
            );
            return responseBuilderWithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                        'ERR_APPLICATION_CANNOT_CANCEL',
                        "The Insurance Application specified is not in a 'In Progress' state.allowing it to be canceled",
                        'insuranceAppId'
                    ),
                ],
                appResult
            );
        }

        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp):

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentOrganizationAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (orgValidation) {
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap.
            logData,
            opName,
            >>>
        );
        if (licenseValidation) {
            return licenseValidation;
        }

        const now = insuranceAppUtils.makeSubmittedDate();
        insuranceApp.recordState = APP_STATE_CANCELED;

        switch (reason?.toLowerCase()) {
            case 'no-rx-permission':
                insuranceApp.resultCode = appResultCode.RC_NO_RX_PERMISSION;
                break;
            case 'no-consent':
                insuranceApp.resultCode = appResultCode.RC_NO_CONSENT;
                break;
            case 'system-unavailable':
                insuranceApp.resultCode = appResultCode.RC_SYSTEM_UNAVAILABLE;
                break;
            case 'user-voided':
                insuranceApp.resultCode = appResultCode.RC_USER_VOIDED;
                break;
            default:
                insuranceApp.resultCode = appResultCode.RC_USER_CANCELED;
                break;
        }

        const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now):
        if (cnt I== 1) {
            logger.error(`ERROR - ${opName}: Cannot update Insurance Application recordState`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceAppId,
            }];
            return responseBuilder.InternalServerError(res);
        }

        Il send an update to CAS to close out the app
        if (reason?.toLowerCase() === 'no-rx-permission') {
            await ipaApiclient.updatePermissionsForcCancelApp(insuranceApp, corrId, logData):
        }
        if (reason?.toLowerCase() =-- 'user-voided') {
            await ipaApiClient.abandonApp(insuranceApp, dataFieldsMap, corrId, logData):
        }

        I/ build response (don't include "progress" or any segment data)
        const respBody = new InsuranceApplicationResponse();
        respBody.insuranceAppId = insuranceApp.insuranceAppId;

        Il attach an AppResult structure to the Submit 200 response to indicate the resultCode.and redirect to Summary Page.
        const appResult = new AppResult(insuranceApp.resultCode, 'Application Canceled');
        appResult.redirect = true;
        appResult.redirecturl = dataFieldsMap.get(dfi.StartAppurlcancel)?.value; // default the
        const rxDeclineUrl = dataFieldsMap.get(dfi.StartAppUrlPrescriptionDecline)?.value;
        if (reason === 'No-Rx-Permission' && rxDeclineUrl) {
            appResult.redirectUrl = rxDeclineUrl;
            appResult.reason = 'Application Canceled - no Rx permission';
        }
        respBody.appResult = appResult;

        return responseBuilder.Ok(res, await decryptInsuranceAppResponse(corrId, jwt, respBody);
    } catch (err) {
        logger.error('ERROR - ${opName}: ${err?.message ? err.message : err}', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_CANCEL_APP',
        });
        return responseBuilder.InternalServerError(res);
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 90. `InsuranceApp/src/orchestrators/DocumentOrchestrator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/orchestrators/DocumentOrchestrator.ts" type=".ts" size="3822" lines="94" chars="3822" startLine="11190" endLine="11287" -->
```ts
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { ipaApiClient } from '../utils/InsuranceProviderAdapterApiClient.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { LogData } from '../models/LogData.js';
import * as applicationOrchestrator from './ApplicationOrchestrator.js';
import * as insuranceAppControllerUtils from '../utils/InsuranceAppControllerUtils.js';
import { AppExperience } from '../models/AppExperience.js';

/**
 * This method is used by both the Direct-To-Consumer and Agent-Assisted
 * experiences to read the contents of a document attached to an insurance
 * application. AA applications will NOT have a session token generated for them
 * and can only be read by agents from the same organization (checked via
 * partner contract number in application data fields), while DTC applications
 * require a session token that must match the one stored on the application
 * record.
 * @param res The response object we are using for the express JS response.
 * @param appExperience Either "DTC" or "AA" for Web (Online) or Agent Assisted, respectively.
 * @param opName The operation name, for logging purposes.
 * @param logData The additional data we want to log. Contains correlation ID, appID, tenantID, and the schema (TTRUSTAGE).
 * @returns An Internal Server Error if something went wrong while reading the document contents, a 404 if the document was not found, or a 200 otherwise.
 */
export const readDocumentContents = async (
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTC" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const appId = logData.insuranceAppId as string;
    const schema = logData.schema as string;

    const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(corrId, schema, appId, tenantId, logData);

    if (!insuranceApp) {
        logger.warn(`WARN - ${opName} - insurance app not found`, logData);
        return responseBuilder.NotFound(res);
    }

    Il validate session or agent authentication and authorization to access this application
    const authValidation = applicationOrchestrator.validateSessionAuthentication(
        appExperience,
        insuranceApp,
        logData,
        opName,
        >>>
    ];
    if (authValidation) {
        return authValidation;
    }

    // build a map of the existing insurance application data fields
    const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

    // validate agent organization authorization for AA experiences
    const orgValidation = applicationOrchestrator.validateAgentOrganizationAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        >>>
    ];
    if (orgValidation) {
        return orgValidation;
    }

    // validate agent license authorization for AA experiences
    const licenseValidation = await applicationOrchestrator.validateAgentLicenseAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        >>>
    ];
    if (licenseValidation) {
        return licenseValidation;
    }

    try {
        const stream = await ipaapiClient.getDocumentContents(corrId, insuranceApp, logData.documentId as string);

        if (Istream)({
            return responseBuilder.NotFound(res);
        }

        return stream.pipe(res).status(200);
    } catch (error) {
        logger.error(`ERROR - ${opName} - Error fetching file: ${error.message}`, { error,...logData });
        return responseBuilder.InternalServerError(res);
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 91. `InsuranceApp/src/orchestrators/PaymentOrchestrator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/orchestrators/PaymentOrchestrator.ts" type=".ts" size="11487" lines="337" chars="11487" startLine="11293" endLine="11633" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, getUserFromJwt, logger, responseBuilder } from 'cmfg-dlx-common';

import { responseBuilderWithAppResult } from '../utils/ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode } from '../models/AppResult.js';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { paymentsUtils } from '../utils/PaymentsUtils.js';
import { checkCaptcha } from '../utils/CaptchaUtils.js';
imnort i navmenteServire 1 from .  (utils/PaymentsAniClient is'.
import { InsuranceApplication } from '../models/InsuranceApp.js';
import { LogData } from '../models/LogData.js';
import * as applicationOrchestrator from './ApplicationOrchestrator.js';
import { insuranceAppUtils } from '../utils/InsuranceAppUtils.js';
import * as insuranceAppControllerUtils from '../utils/InsuranceAppControllerUtils.js';
import { AppExperience } from '../models/AppExperience.js';
import { CaptchaAction } from '../models/CaptchaAction.js';
import { getJwt } from '../utils/AuthorizationUtils.js';

Il interface to facilitate the return of the validation helper function below
interface ValidateAndPrepareResult {
    success: boolean;
    response?: MicroserviceResponse;
}

// Encapsulates operation context to keep helper parameter count low (SonarCloud compliance)
interface PaymentOperationContext {
    corrId: string;
    schema: string;
    tenantId: string;
    user: string;
    appExperience: AppExperience;
    opName: string;
    res: MicroserviceResponse;
}

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader !== undefined;
};

// split this out for sonarcloud's sake. less cognitive complexity! yay!
const validateAndPrepareInsuranceApp = async (
    insuranceApp: InsuranceApplication,
    logData: LogData,
    context: PaymentOperationContext
): Promise<ValidateAndPrepareResult> => {
    const { corrId, schema, tenantId, user, appExperience, opName, res } = context;
    Il validate session or agent authentication and authorization to update this application
    const authValidation = applicationOrchestrator.validateSessionAuthentication(
        appExperience,
        insuranceApp,
        logData,
        opName,
        >>>
    ];
    if (authValidation) {
        return { success: false, response: authValidation };
    }

    if (insuranceAppUtils.isAppExpired(insuranceApp)) {
        await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp, "Expired', user);
        return { success: false, response: responseBuilder.NotFound(res) };
    }

    const insuranceFormId = insuranceApp.insuranceForm.formId;
    const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
    logger.debug(`Read ${insuranceApp.segments.length} segments from database`, {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceFormId.
        insuranceFormName,
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    Il parse the JSON structure of each segment to inflate into objects
    insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData);
    logger.debug('Inflated segments', {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema.
        insuranceFormId.
        insuranceFormName,
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    Il build a map of the existing insurance application data fields
    const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

    // validate agent organization authorization for AA experiences
    const orgValidation = applicationOrchestrator.validateAgentOrganizationAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        >>>
    ];
    if (orgValidation) {
        return { success: false, response: orgValidation };
    }

    // validate agent license authorization for AA experiences
    const licenseValidation = await applicationOrchestrator.validateAgentLicenseAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        >>>
    ];
    if (licenseValidation) {
        return { success: false, response: licenseValidation };
    }

    return { success: true };
};

export const getCreditCardPaymentDetails = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    opName: string.
    outerLogData?: LogData
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getUserFromJwt();
    const tenant = await dlxTenantApiClient.getTenant(corrId);
    const { id: tenantId, tenantSchema: schema } - tenant;
    const { insuranceAppId } = req.params;
    const { uID } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    try {
        const logData = {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            sessionId,
            ...outerLogData,
        };

        const route = appExperience === AppExperience.AGENT_ASSISTED ? 'agent' : 'public';
        logger.info(`GET /v1/${route}/card-payment/metadata`, logData);

        const insuranceAppResult = await applicationOrchestrator.getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            true,
            logData,
            false
        );
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        const prepResult = await validateAndPrepareInsuranceApp(insuranceApp, logData, {
            corrId,
            schema,
            tenantId.
            user.
            appExperience,
            opName,
            res,
        });
        if (IprepResult.success) {
            return prepResult.response as MicroserviceResponse;
        }

        const paymentDetails = await paymentsService.getPaymentDetails(
            corrId,
            tenantId.
            tenant.contractNumber,
            tenant.defaultMerchantId.
            uID,
            logData,
            getJwt(req)
        );
        const ccFields: Record<string, string> | undefined = await paymentsUtils.updateAppFields(
            corrId,
            schema,
            insuranceApp,
            paymentDetails
        );

        if(IccFields) {
            logger.warn(`${opName} - uID provided has not been processed`, logData);
            return responseBuilder.NotFound(res);
        }

        return responseBuilder.Ok(res, ccFields);
    } catch (err) {
        logger.error(`ERROR - ${opName} Error: ${err.message}`, {
            corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_GET_CREDIT_CARD_PAYMENT_DETAILS',
        });
        return responseBuilder.InternalServerError(res);
    }
};

export const getCreditCardPaymentIframe = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    opName: string.
    outerLogData?: LogData
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getUserFromJwt();
    const tenant = await dlxTenantApiClient.getTenant(corrId);
    const { id: tenantId, tenantSchema: schema } - tenant;
    const { insuranceAppId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const isAgent: boolean = appExperience === AppExperience.AGENT_ASSISTED;
    if (!isAgent && (process.env.CREDIT_CARD_PAYMENT_ENABLED ?? 'true').toLowerCase() !=='true') {
        logger.warn(`WARN - ${opName} - credit card payment is disabled`, {
            correlationId: corrId,
            insuranceAppId,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('ERR_FEATURE_UNAVAILABLE', 'Credit card payment is temporarily unavailable.'),
        ]);
    }

    let insuranceApp: InsuranceApplication I undefined;

    try {
        const logData = {
            correlationId: corrId,
            actorId: user,
            tenantId.
            schema,
            insuranceAppId,
            sessionId,
            ...outerLogData,
        };

        const route = isAgent ? 'agent' : 'public';

        logger.info(`GET /v1/${route}/card-payment-url/${insuranceAppId}`, logData);

        const insuranceAppResult = await applicationOrchestrator.getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            true,
            logData,
            false
        );
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        insuranceApp = insuranceAppResult as InsuranceApplication;

        const prepResult = await validateAndPrepareInsuranceApp(insuranceApp, logData, {
            corrId,
            schema,
            tenantId.
            user.
            appExperience,
            opName,
            res,
        });
        if (IprepResult.success) {
            return prepResult.response as MicroserviceResponse;
        }

        const captcha = await checkCaptcha(
            corrId,
            req,
            res,
            appExperience,
            CaptchaAction.PAYMENT,
            insuranceApp,
            logData
        );
        if (isMicroserviceResponse(captcha)) {
            return captcha;
        }

        const iframeResponse = await paymentsService.getIFrameUrl(
            corrId,
            tenantId,
            tenant.contractNumber,
            tenant.defaultMerchantId,
            process.env.FICUS_BOOKING_EXAMPLE_CHASE_FORM_NAME,
            logData,
            getJwt(req)
        );
        if (!iframeResponse.iframeUrl) {
            throw new Error('Payments service did not return an iframe URL');
        }
        return responseBuilder.Ok(res, iframeResponse.iframeUrl);
    } catch (err) {
        logger.error(`ERROR - ${opName} Error: ${err.message}`, {
            corrId,
            actorId: user,
            tenantId.
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_GET_CREDIT_CARD_PAYMENT_IFRAME',
        });

        // Check if error has a status code (from payment API)
        if (err.status =-- 400) {
            return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_PAYMENT_REQUEST', err.message)1);
        }
        if (err.status =-- 429) {
            if (insuranceApp) {
                await insuranceAppRepo.updateInsuranceAppStateAsync(
                    corrId,
                    schema,
                    insuranceApp.
                    'Rate Limit Reached',
                    >>>>
                );
            }
            const result = new AppResult(appResultCode.RC_MAX_BILL_VERIFY, 'Could not verify Card info');
            result.redirect = true;
            return responseBuilderWithAppResult.BadRequest(res, [], result);
        }

        return responseBuilder.InternalServerError(res);
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 92. `InsuranceApp/src/repositories/__test__/AppLanguageRepo.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/repositories/__test__/AppLanguageRepo.test.ts" type=".ts" size="2767" lines="69" chars="2767" startLine="11639" endLine="11711" -->
```ts
import { sqlExecutor } from 'cmfg-dlx-common';
import type * as Tedious from 'tedious';
import { readAppLanguageRecords  from '../AppLanguageRepo.js';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';

describe('AppLanguageRepo Test Cases', () => {
    let generatedQueries: any[] = [];
    let params: any = {};

    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
        generatedQueries = [];
        params = {};
    });

    function setupSqlExecutorMock(returnValue: any[]) {
        sqlExecutor.executeAsync = jest
            .fn()
            .moCkImplementation((query: string, beforeExecute: (request: Tedious.Request) => void)=>
                beforeExecute({
                    // eslint-disable-next-line no-return-assign
                    addParameter: (paramName: string, value: any) => (params[paramName] =value),
                } as any);
                generatedQueries.push(query);
                return returnValue;
            });
    }

    const resultMap = new Map<string, any>();

    function setupSqlExecutorGetMock() {
        setupSqlExecutorMock([resultMap]);
    }

    Il create a map of column values to return in mocked db call
    resultMap.set('App_Usage_Code', AppUsageCodes.USAGE_RX_AUTH);
    resultMap.set('Product_Code', '2016 SITERM80');
    resultMap.set('States_List', ***);
    resultMap.set('App_Language_Text', '## Prescription Record Authorization\n\nLanguage for all states.');
    resultMap.set('Create_Date', new Date('2025-01-01'));

    test('Read App Language records - query string', async () => {
        setupSqlExecutorGetMock();
        const readQuery: string =
            · SELECT App_Usage_Code, Product_Code, States_List, App_Language_Text · +
            · FROM dbo.Product_State_App_Language_tb · +
            · WHERE App_Usage_Code = @usageCode AND Product_Code = @productCode · +
            · ORDER BY States_List ASC ';

        const recs = await readAppLanguageRecords('corr-id', AppUsageCodes.USAGE_RX_AUTH, '2016SITERM80');

        expect(generatedQueries[0]).toEqual(readQuery);
        expect(recs?.length).toBe(1);
        if (undefined |=- recs) {
            expect(recs[0].appUsageCode).toBe(AppUsageCodes.USAGE_RX_AUTH);
            expect(recs[0].productCode).toBe('2016 SITERM80');
            expect(recs[0].statesList).toBe(***);
            expect(recs[0].appLanguage).toContain('Language for all states');
        }
    });

    test('Read App Language records - No records found', async () => {
        sqlExecutor.executeAsync = jest.fn().mockResolvedValue([]);
        const recs = await readAppLanguageRecords('corr-id', AppUsageCodes.USAGE_RX_AUTH, "UNKNOWN");
        expect(recs).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 93. `InsuranceApp/src/repositories/AppLanguageRepo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/repositories/AppLanguageRepo.ts" type=".ts" size="1732" lines="46" chars="1732" startLine="11717" endLine="11766" -->
```ts
import { logger, sqlExecutor } from 'cmfg-dlx-common';
import * as Tedious from 'tedious';
import { AppLanguageRecord } from '../models/AppLanguageRecord.js';

export const readAppLanguageRecords = async (
    correlationId: string.
    usageCode: string,
    productCode: string
): Promise<AppLanguageRecord[] I undefined> => {
    const readQuery =
        ' SELECT App_Usage_Code, Product_Code, States_List, App_Language_Text ' +
        : FROM dbo.Product_State_App_Language_tb ' +
        ' WHERE App_Usage_Code = @usageCode AND Product_Code = @productCode ' +
        * ORDER BY States_List ASC ';

    const result = await sqlExecutor.executeAsync(readQuery, (request) => {
        logger.debug('Read App Language records', { correlationId, usageCode, productCode });
        request.addParameter('usageCode', Tedious.TYPES.NVarChar, usageCode);
        request.addParameter('productCode', Tedious.TYPES.NVarChar, productCode);
    });

    if (result.length > 0) {
        logger.debug('Read App Language records found', {
            correlationId,
            recordCount: result.length,
            usageCode,
            productCode.
        });

        const records: AppLanguageRecord[] = [];
        for (let i: number = O; i < result.length; i++) {
            const rec = new AppLanguageRecord(
                result[i].get('App_Usage_Code'),
                result[i].get('Product_Code'),
                result[i].get('States_List'),
                result[i].get('App_Language_Text')
            );
            records.push(rec);
        }
        return records;
    }

    logger.warn('WARN - No Application Language records found in DB', { correlationId, usageCode, productCode });
    return undefined;
};

```
<!-- CODESCAN_FILE_END -->

---

### 94. `InsuranceApp/src/repositories/InsuranceAppRepo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/repositories/InsuranceAppRepo.ts" type=".ts" size="80943" lines="1635" chars="80943" startLine="11772" endLine="13410" -->
```ts
/* istanbul ignore file */
/* eslint-disable class-methods-use-this, no-param-reassign */
import { dlxConnectionPool, logger, setTenantSchemaWithString } from 'cmfg-dlx-common';
import * as Tedious from 'tedious';
import { Base64 } from 'js-base64';
import moment from 'moment';
import { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { insuranceAppUtils } from '../utils/InsuranceAppUtils.js';
import { extractTokenSubsFromTemplateSpec } from '../utils/TemplateTokenUtils.js';
import type { InsuranceAppState } from '../models/InsuranceAppStates.js';

class InsuranceApplicationRepo {
    Il get a Insurance Application record from a Insurance Application Template
    ll (used when creating a new Insurance Application based on a Insurance Application
    public getInsuranceAppFromTemplateAsync = async (
        corrId: string,
        schema: string,
        insuranceFormId: string,
        tenantId: string,
        logData: LogData = {}
    ): Promise<InsuranceApplication I undefined> => {
        return new Promise<InsuranceApplication>(resolve, reject) => {
            const recSet = [];

            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        tenantId,
                        schema,
                        insuranceFormId,
                        errorCode: ''ERR_DB_cONN_FAILED',
                        ...logData.
                    });
                    reject(err);
                    return;
                }

                const readQuery = setTenantSchemaWithString(
                    schema,
                    ' SELECT TOP 1 t.Insurance_App_Template_ID, t.Insurance_App_Data_Values, t.Progress_JSON, ' +
                         ` t.Sections_Count, t.Sections_Required, t.Segments_Count, t.Segments_Required, ' +
                         ` t.Insurance_Form_Specification_JSON, f.Form_Name, f.Form_Version, : +
                         ` p.Product_ID, p.Product_Name, p.Product_Version, ' +
                         ` p.Product_Category, p.Product_Type, p.Product_SubType, : +
                         ` p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration ' +
                         : FROM tenant-sChema.Insurance_Application_Template_tb t, tenant-schema.Insurance_Form_Reference_tb f, tenant-schema.Product_Reference_tb p ' +
                         · WHERE t.Insurance_Form_ID = f.Insurance_Form_ID AND f.Form_Core_Product_ID = p.Product_ID · +
                        `` AND f.Tenant_ID = @tenantId AND t.Insurance_Form_ID -@insuranceFormId AND f.Insurance_Form_Record_state = 'Active' " +
                        · ORDER BY Create_Date DESC '
                );

                const request = new Tedious.Request(readQuery, async (sqlErr, rc, _) => {
                    logger.debug(`Insurance App Template Count: ${rc}`, { correlationId: corrId, ...logData });
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            sqlQuery: readQuery.
                            tenantId,
                            insuranceFormId.
                            errorCode: 'ERR_SQL__REQUEST',
                            ...logData,
                        });
                        reject(sqlErr);
                    }
                });

                request.addParameter('insuranceFormId', Tedious.TYPES.NVarChar, insuranceFormId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

                logger.info('Read Insurance Application Template record for Form', {
                    correlationId: corrId.
                    tenantId,
                    schema,
                    insuranceFormId,
                    ...logData,
                });

                request.on('row', (columns) => {
                    try {
                        let i = O;
                        const rec = new InsuranceApplication();
                        rec.insuranceForm.formId = insuranceFormId;

                        rec.insuranceAppTemplateId = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.progressJSON = columns[i++].value;
                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        const specJson: any = columns[i++].value;
                        rec.tokenSubstitutions = extractTokenSubsFromTemplateSpec(corrId, specJson);

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name = columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;

                        const idleDays = columns[i++].value;
                        rec.idleDays = idleDays != null ? idleDays : O;
                        const expireDays = columns[i++].value;
                        rec.expireDays = expireDays != null ? expireDays : 0;

                        recSet.push(rec);
                    }catch (err) {
                        logger.exception('ERROR - mapping db result to InsuranceApplication()', err.{
                            correlationId: corrId,
                            tenantId,
                            schema.
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                            ...logData,
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc, _more, status, _rows) => {
                    logger.debug(
                        `Status: ${status}, Found ${recSet.length} Insurance Application Template record in database`,
                        {
                            correlationId: corrId,
                            ...logData,
                        }
                    );
                    if (recSet.length > 1) {
                        logger.warn(
                            `WARN - Found ${recSet.length} Insurance App Template records for Insurance Form ${insuranceFormId}, expect only 1, using most recent`,
                            logData
                        ];
                    }
                    if (recSet.length > 0) {
                        resolve(recSet[0]);
                        return;
                    }
                    resolve(undefined); I/ record not found
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    Il create a new Insurance Application record
    public createInsuranceAppAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        memberNumber: string | undefined,
        user: string,
        logData: LogData = {}
    ): Promise<number> => {
        user = user ?? 'TRUSTAGE';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                        ...logData.
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    ' INSERT INTO tenant-schema.Insurance_Application_tb · +
                        · ( Insurance_App_ID, Consumer_ID, Consumer_Member_Number, Product_Code, CoBrand_Contract_Number, CoBrand_Display_Name, CU_Contract_Number, Core_Product_ID, Insurance_Form_ID, Insurance_App_RecordState, ' +
                        `   External_System, External_Application_ID, External_App_Status, External_App_SubStatus, External_Billing_Status, External_Insured_Status, External_Underwriting_Status, ' +
                        `   Insurance_App_Version, Insurance_App_Data_Values, Indicator_Complete, Progress_JSON, · +
                        `   Sections_Count, Sections_Complete, Sections_Required, Segments_Count, Segments_Complete, Segments_Required, ' +
                        `   Submitted_Date, Quote__JSON, Health_Questions__JSON, ' +
                        `   Core_Product_Specification_JSON, Created_By, Updated_By.Insurance_App_First_Name, Insurance_App_Last_Name, Insurance_App_Hash_Last_Four_SSN, Insurance_App_Encrypted_Last_Four_SSN, a.Insurance_App_Encrypted_SSN, ' +
                        `   Traversal_Sequence, Progress_Rule_Results, Create_Date,
                         `  Redirect_ID, Redirect_Use_Cnt, Redirect_Use_Limit, CoBrand_Tracking_ID, CoBrand_Info_JSON, ' +
                         `  Primary_Group_Value, Secondary_Group_Value, App_Source, App_Session_Token, Encrypted_IP_Address) ' +
                         · VALUES ( @insuranceAppId, @consumerId, @memberNumber, @productCode, @coBrandContractNumber, @coBrandDisplayName, @cuContractNumber, @coreProductId, @insuranceFormId, @recordState, ' +
                         ` @externalSystem, @externalAppId, @externalAppStatus, @externalAppSubStatus, @externalBillingStatus, @externalInsuredStatus, @externalUnderwritingStatus, ' +
                         ` @insuranceAppVersion, @insuranceAppDataValues, @complete.@progressJSON,· +
                         ` @sectionsCount, @sectionsComplete, @sectionsRequired, @segmentsCount, @segmentsComplete, @segmentsRequired, ' +
                         ` @submittedDate, @quoteJSON, @healthQuestionsJSON, @productSpec, @user, @user, @insuranceAppFirstName, @insuranceAppLastName, ' +
                         ` @insuranceAppHashLastFourSSN, @insuranceAppEncryptedLastFourSSN, @insuranceAppEncryptedSSN, @traversalSequence.  @progressRuleResults, ' +
                         ` @createDate, @lastUpdatedDate, @lastActivityDate, ' +
                         ` @redirectId, @redirectUseCnt, @redirectUseLimit, @coBrandTrackingId, @coBrandInfoJSON, ' +
                         ` @primaryGroupValue, @secondaryGroupValue, @source, @sessionToken,
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr) {
                        logger.exception(
                            'ERROR - InsuranceApplicationRepoV2.createInsuranceAppAsync SQL Error',
                            sqlErr.
                            {
                                correlationId: corrId,
                                sqlQuery: queryStr,
                                errorCode: 'ERR_SQL_REQUEST',
                                ...logData,
                            }
                        ];
                        reject(sqlErr);
                    } else {
                        logger.debug(
                            `InsuranceApplicationRepOV2.createInsuranceAppAsync inserted Row count: ${rowCount}`,
                            logData
                        ];
                        resolve(rowCount);
                    }
                });

                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceApp.insuranceAppId);
                request.addParameter('consumerId', Tedious.TYPES.NVarChar, insuranceApp.consumerId);
                request.addParameter('memberNumber', Tedious.TYPES.NVarChar, memberNumber);
                request.addParameter('productCode', Tedious.TYPES.NVarChar, insuranceApp.productCode);
                request.addParameter(
                    'coBrandContractNumber',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.coBrandingContractNumber
                );
                request.addParameter('coBrandDisplayName', Tedious.TYPES.NVarChar.insuranceApp.coBrandingDisplayName);
                request.addParameter(
                    'cuContractNumber',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.creditUnionContractNumber
                );
                request.addParameter('coreProductId', Tedious.TYPES.NVarChar, insuranceApp.coreProduct.productId);
                request.addParameter('insuranceFormId', Tedious.TYPES.NVarChar, insuranceApp.insuranceForm.formId);
                request.addParameter('recordState', Tedious.TYPES.NVarChar, insuranceApp.recordState);

                request.addParameter('externalSystem', Tedious.TYPES.NVarChar, insuranceApp.externalSystem);
                request.addParameter('externalAppId', Tedious.TYPES.NVarChar, insuranceApp.externalAppId);
                request.addParameter('externalAppStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppStatus);
                request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubStatus);
                request.addParameter(
                    'externalBillingStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingStatus
                );
                request.addParameter(
                    'externalInsuredStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredStatus
                );
                request.addParameter(
                    'externalUnderwritingStatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingStatus
                );

                request.addParameter('insuranceAppVersion', Tedious.TYPES.SmallInt, insuranceApp.insuranceAppVersion);
                request.addParameter(
                    'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                );
                request.addParameter('complete', Tedious.TYPES.Bit, insuranceApp.complete);
                request.addParameter('progressJSON', Tedious.TYPES.NVarChar, insuranceApp.progressJSON);

                request.addParameter('sectionsCount', Tedious.TYPES.TinyInt,
                request.addParameter('sectionsComplete', Tedious.TYPES.TinyInt, insuranceApp.sectionsComplete);
                request.addParameter('sectionsRequired', Tedious.TYPES.TinyInt, insuranceApp.sectionsRequired);
                request.addParameter('segmentsCount', Tedious.TYPES.TinyInt, insuranceApp.segmentsCount);
                request.addParameter('segmentsComplete', Tedious.TYPES.TinyInt, insuranceApp.segmentsComplete);
                request.addParameter('segmentsRequired', Tedious.TYPES.TinyInt, insuranceApp.segmentsRequired);

                request.addParameter('submittedDate', Tedious.TYPES.NVarChar, insuranceApp.submittedDate);
                request.addParameter('quoteJSON', Tedious.TYPES.NVarChar.insuranceApp.quoteJSON);
                request.addParameter('healthQuestionsJSON', Tedious.TYPES.NVarChar, insuranceApp.healthQuestionsJSON);

                request.addParameter('productSpec', Tedious.TYPES.NVarChar, insuranceApp.coreProductSpecificationJSON);
                request.addParameter('user', Tedious.TYPES.NVarChar, user);

                request.addParameter(
                    'insuranceAppFirstName'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppFirstName
                ); I/ Not set currently. Set later, if needed
                request.addParameter('insuranceAppLastName', Tedious.TYPES.NVarChar, insuranceApp.insuranceAppLastName); I/ Not set currently. Set later, if needed
                request.addParameter(
                    'insuranceAppHashLastFourSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppHashLastFourSSN
                );
                request.addParameter(
                    'insuranceAppEncryptedLastFourSSN'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedLastFourSSN
                );
                request.addParameter(
                    'insuranceAppEncryptedSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedSSN
                );

                request.addParameter('lastActivityDate', Tedious.TYPES.DateTime2, insuranceApp.lastActivityDate);
                request.addParameter('redirectId', Tedious.TYPES.NVarChar, insuranceApp.redirectId);
                request.addParameter('redirectUseCnt', Tedious.TYPES.Int.insuranceApp.redirectUseCnt);
                request.addParameter('redirectUseLimit', Tedious.TYPES.Int, insuranceApp.redirectUseLimit);
                request.addParameter('coBrandTrackingId', Tedious.TYPES.NVarChar, insuranceApp.coBrandingTrackingId);
                request.addParameter('coBrandInfoJSON', Tedious.TYPES.NVarChar, insuranceApp.coBrandingInfoJSON);

                request.addParameter('primaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.primaryGroupValue);
                request.addParameter('secondaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.secondaryGroupValue);

                request.addParameter('source', Tedious.TYPES.NVarChar, insuranceApp.source);
                request.addParameter('sessionToken', Tedious.TYPES.NVarChar, insuranceApp.sessionToken);
                request.addParameter('encryptedIpAddress', Tedious.TYPES.NVarChar.insuranceApp.encryptedIpAddress);

                if(
                    (!insuranceApp.traversalSequence || insuranceApp.traversalSequence.length === 0) &&
                    insuranceApp.segments &&
                    insuranceApp.segments.length > 0
                ) {
                    const firstSegment = insuranceApp.segments.find((segment) => Isegment.hidden);
                    insuranceApp.traversalSequence =[`(${firstSegment.sectionNumber},${firstSegment.segmentNumber})`];
                }

                request.addParameter(
                    `traversalSequence',
                    Tedious.TYPES.NVarChar,
                    JSON.stringify(insuranceApp.traversalSequence)
                );
                request.addParameter('progressRuleResults', Tedious.TYPES.NVarChar,

                request.addParameter('createDate', Tedious.TYPES.DateTime2, insuranceApp.createdDate);
                request.addParameter('lastUpdatedDate', Tedious.TYPES.DateTime2, insuranceApp.lastUpdatedDate);

                logger.info('Insert Insurance Application', {
                    correlationId: corrId.
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Read a full Insurance Application record
    public getConsumerInsuranceAppAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        tenantId: string,
        logData: Record<string, unknown> = {}
    ): Promise<InsuranceApplication I undefined> => {
        return new Promise<InsuranceApplication>(resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        tenantId,
                        schema,
                        insuranceAppId,
                        errorCode: ''ERR_DB_CONN_FAILED',
                        ...logData.
                    });
                    reject(err);
                    return;
                }

                const query = 'SELECT
        a.Consumer_ID, a.Consumer_Member_Number, a.Core_Product_ID, a.Insurance_Form_ID, a.Insurance_App_RecordState, a.Product_Code, a.App_Session_Token, a.Encrypted_IP_Address,
        a.External_System, a.External_Application_ID, a.External_App_Status, a.External_App_SubStatus, a.External_Billing_Status, a.External_Insured_Status, a.External_Underwriting_Status,
        a.Insurance_App_Version, a.Insurance_App_Data_Values, a.Indicator_Complete, a.Progress_JSON,
        a.Sections_Count, a.Sections_Complete, a.Sections_Required, a.Segments_Count, a.Segments_Complete, a.Segments_Required,
        a.Submitted_Date, a.Quote_JSON, a.Health_Questions__JSON, a.Core_Product_Specification_JSON, a.CoBrand_Contract_Number, a.CoBrand_Display_Name, a.CU_Contract_Number, a.App_Source.
        a.Insurance_App_First_Name, a.Insurance_App_Last_Name, a.Insurance_App_Hash_Last_Four_SSN, a.Insurance_App_Encrypted_Last_Four_SSN, a.Insurance_App_Encrypted_SSN,
        f.Form_Name, f.Form_Version, f.Form_Template_Type,
        p.Product_ID, p.Product_Name, p.Product_Version,
        p.Product_Category, p.Product_Type, p.Product_SubType, p.Product_Template_ID, p.Tenant_ID,
        p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration,
        a.Last_Updated_Date, a.Create_Date, a.Submit_Count,
        a.Traversal_Sequence, a.Progress_Rule_Results,
        a.Primary_Group_Value, a.Secondary_Group_Value,
        a.Redirect_ID, a.Redirect_Use_Cnt, a.Redirect_Use_Limit, a.CoBrand_Tracking_ID, a.CoBrand_Info__JSON, a.Result_Code.
        t.Insurance_Form_Specification_JSON, t.Insurance_App_Template_Data_Values
        FROM tenant-schema.Insurance_Application_tb a
        JOIN tenant-schema.Insurance_Form_Reference_tb f on a.Insurance_Form_ID =f.Insurance_Form_ID
        JOIN tenant-schema.Product_Reference_tb p on p.Product_ID = a.Core_Product_ID
        OUTER APPLY
        (
          SELECT TOP 1 Insurance_Form_Specification_JSON, Insurance_App_Data_Values as Insurance_App_Template_Data_Values
          FROM tenant-schema.Insurance_Application_Template_tb t
          where t.Insurance_Form_ID = a.Insurance_Form_ID
          ORDER BY t.Create_Date DESC
        )ｔ
        WHERE
          a.Insurance_App_ID = @insuranceAppId
        `;

                const readQuery = setTenantSchemaWithString(schema, query);

                const request = new Tedious.Request(readQuery, async (sqlErr, rc, _) => {
                    if(sqlErr) {
                        logger.exception('ERROR - getConsumerInsuranceAppAsync SQL Error', sqlErr,{
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: readQuery.
                            tenantId,
                            insuranceAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                            ...logData,
                        });
                        logger.info('getConsumerInsuranceAppAsync sql error query', { corrId, query, ...logData });
                        reject(sqlErr);
                        return;
                    }
                    logger.debug(`Insurance App Count: ${rc}`, { correlationId: corrId });
                });

                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceAppId);
                //        request.addParameter("tenantId", Tedious.TYPES.NVarChar, tenantId);

                logger.info(`Read Insurance Application record for: ${insuranceAppId}`, {
                    correlationId: corrId,
                    insuranceAppId,
                    ...logData,
                });

                request.on('row', (columns) => {
                    try {
                        let ｉ= 0;
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = insuranceAppId;

                        rec.consumerId = columns[i++].value;
                        rec.memberNumber = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.insuranceForm.formId = columns[i++].value;
                        rec.recordState = columns[i++].value;
                        rec.productCode = columns[i++].value;
                        rec.sessionToken = columns[i++].value;
                        rec.encryptedIpAddress = columns[i++].value;

                        rec.externalSystem = columns[i++].value;
                        rec.externalAppId = columns[i++].value;
                        rec.externalAppStatus = columns[i++].value;
                        rec.externalAppSubStatus = columns[i++].value;
                        rec.externalBillingStatus = columns[i++].value;
                        rec.externalInsuredStatus = columns[i++].value;
                        rec.externalUnderwritingStatus = columns[i++].value;

                        rec.insuranceAppVersion = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.complete = columns[i++].value > 0;
                        rec.progressJSON = columns[i++].value;

                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsComplete = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsComplete = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        rec.submittedDate = columns[i++].value;
                        rec.quoteJSON = columns[i++].value;
                        rec.healthQuestionsJSON = columns[i++].value;
                        rec.coreProductSpecificationJSON = columns[i++].value;

                        rec.coBrandingContractNumber = columns[i++].value;
                        rec.coBrandingDisplayName = columns[i++].value;
                        rec.creditUnionContractNumber = columns[i++].value;
                        rec.source = columns[i++].value;

                        rec.insuranceAppFirstName = columns[i++].value;
                        rec.insuranceAppLastName = columns[i++].value;

                        rec.insuranceAppHashLastFourSSN = columns[i++].value;
                        rec.insuranceAppEncryptedLastFourSSN = columns[i++].value;
                        rec.insuranceAppEncryptedSSN = columns[i++].value;

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.insuranceForm.formTemplateType = columns[i++].value;

                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name = columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;
                        rec.coreProduct.productTemplateId = columns[i++].value;
                        rec.coreProduct.tenantId = columns[i++].value;

                        rec.idleDays = columns[i++].value;
                        rec.expireDays = columns[i++].value;

                        rec.lastUpdated = columns[i++].value;
                        rec.lastUpdatedDate = rec.lastUpdated;
                        rec.createdDate = columns[i++].value;

                        rec.submitCount = columns[i++].value;

                        const traversalSequence = columns[i++].value;
                        rec.traversalSequence = traversalSequence ?JSON.parse(traversalSequence) : [1;

                        rec.customRulesCache =insuranceAppUtils.customRuleResultsFromString(columns[i++].value);

                        rec.primaryGroupValue = columns[i++].value;
                        rec.secondaryGroupValue = columns[i++].value;

                        rec.redirectId - columns[i++].value;
                        rec.redirectUseCnt - columns[i++].value;
                        rec.redirectUselimit - columns[i++].value;
                        rec.coBrandingTrackingId = columns[i++].value;
                        rec.coBrandingInfoJSON = columns[i++].value;
                        rec.resultCode - columns[i++].value;

                        const insuranceFormSpecificationJson = columns[i++].value;
                        rec.formStructureVersion = insuranceFormSpecificationJson
                            ? (JSON.parse(insuranceFormSpecificationJson)?.formStructureVersion)
                            :0:

                        rec.insuranceAppTemplateDataValues = columns[i++].value;

                        recSet.push(rec);
                    } catch (err) {
                        logger.exception('ERROR - Read App Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            tenantId,
                            schema.
                            insuranceAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc, _more, status, _rows) => {
                    logger.debug(`Status: ${status}, Found ${recSet.length} Insurance Application record in database`, {
                        correlationId: corrId,
                    });
                    if (recSet.length === 1) {
                        resolve(recSet[0]);
                        return;
                    }
                    resolve(undefined); I/ record not found
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a Insurance Application record
    public updateInsuranceAppAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        updatedBy: string.
        now?: string
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: ''ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                logger.debug('Submitted Date', {
                    correlationId: corrId,
                    submittedDate: insuranceApp.submittedDate,
                });

                // NOTE, make sure the lastUpdated timestamp has not changed since the record was last read
                const queryStr = setTenantSchemaWithString(
                    schema,
                     · UPDATE tenant-schema.Insurance_Application_tb SET · +
                         ` Insurance_App_RecordState = @recordState, ' +
                         ` External_Application_ID = @externalAppId, ' +
                         ` External_App_Status = @externalAppStatus, ' +
                         ` External_App_SubStatus = @externalAppSubStatus, · +
                         ` External_Billing_Status = @externalBillingStatus, ' +
                         ` External_Insured_Status = @externalInsuredStatus, ' +
                         ` External_Underwriting_Status = @externalUnderwritingStatus, ' +
                         ` Insurance_App_Data_Values = @insuranceAppDataValues, · +
                         ` Quote_JSON = @quoteJson, ' +
                         ` Indicator_Complete = @complete, Progress_JSON = @progressJSON, ' +
                         ` Sections_Count = @sectionsCount, Sections_Complete =@sectionsComplete, Sections_Required = @sectionsRequired, ' +
                         ` Segments_Count = @segmentsCount, Segments_Complete =@segmentsComplete, Segments_Required = @segmentsRequired, ' +
                         ` Submitted_Date = @submittedDate, ' +
                         ` Updated_By = @user,' +
                        `  Submit_Count = @submitCount, ${now I= null ? ·  Last_Updated_Date =@currTimestamp,` : '"$t
                            now != null ?·   Last_Activity_Date = @currTimestamp, ' : *.
                        }  Insurance_App_First_Name = @insuranceAppFirstName, ~ +
                         ` Insurance_App_Last_Name = @insuranceAppLastName, ' +
                         ` Insurance_App_Hash_Last_Four_$SN = @insuranceAppHashLastFourSSN, ' +
                         ` Insurance_App_Encrypted_Last_Four_SSN =@insuranceAppEncryptedLastFourSSN, : +
                         ` Insurance_App_Encrypted_SSN = @insuranceAppEncryptedSSN, · +
                         ` Traversal_Sequence = @traversalSequence, ' +
                         ` Progress_Rule_Results = @progressRuleResults, ° +
                         ` Primary_Group_Value = @primaryGroupValue, ' +
                        `  Secondary_Group_Value = @secondaryGroupValue, $t
                            undefined !== insuranceApp.redirectId ? ·  Redirect_ID =@redirectId,':*
                        }  Redirect_Use_Cnt = @redirectUseCnt, ~ +
                         ` Redirect_Use_Limit = @redirectUselimit, ' +
                         ` CoBrand_Tracking_ID = @coBrandTrackingId, ' +
                         ` CoBrand_Info_JSON = @coBrandInfoJSON, ' +
                         ` Encrypted_IP_Address = @encryptedIpAddress, · +
                        `  Result_Code = @resultCode ' +
                        · WHERE Insurance_App_ID = @insuranceAppId ·
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.info(`updateInsuranceAppAsync => Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('recordState', Tedious.TYPES.NVarChar, insuranceApp.recordState);

                request.addParameter('externalAppId', Tedious.TYPES.NVarChar, insuranceApp.externalAppId);
                request.addParameter('externalAppStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppStatus);
                request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubStatus);
                request.addParameter(
                    'externalBillingStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingStatus
                );
                request.addParameter(
                    'externalInsuredStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredStatus
                );
                request.addParameter(
                    'externalUnderwritingStatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingStatus
                );

                request.addParameter(
                    'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                );
                request.addParameter('quoteJson', Tedious.TYPES.NVarChar.insuranceApp.quoteJSON);

                request.addParameter('complete', Tedious.TYPES.Bit, insuranceApp.complete);
                request.addParameter('progressJSON', Tedious.TYPES.NVarChar, insuranceApp.progressJSON);

                request.addParameter('sectionsCount', Tedious.TYPES.TinyInt, insuranceApp.sectionsCount);
                request.addParameter('sectionsComplete', Tedious.TYPES.TinyInt, insuranceApp.sectionsComplete);
                request.addParameter('sectionsRequired', Tedious.TYPES.TinyInt, insuranceApp.sectionsRequired);
                request.addParameter('segmentsCount', Tedious.TYPES.TinyInt,
                request.addParameter('segmentsComplete', Tedious.TYPES.TinyInt, insuranceApp.segmentsComplete);
                request.addParameter('segmentsRequired', Tedious.TYPES.TinyInt, insuranceApp.segmentsRequired);
                request.addParameter('submittedDate', Tedious.TYPES.DateTime2, insuranceApp.submittedDate);
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter('submitCount', Tedious.TYPES.TinyInt, insuranceApp.submitCount);

                if (now |= null) {
                    request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                }
                request.addParameter('lastUpdated', Tedious.TYPES.DateTime2, insuranceApp.lastUpdated);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                request.addParameter(
                    'insuranceAppFirstName'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppFirstName
                );
                request.addParameter('insuranceAppLastName', Tedious.TYPES.NVarChar, insuranceApp.insuranceAppLastName);

                request.addParameter(
                    'insuranceAppHashLastFourSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppHashLastFourSSN
                );
                request.addParameter(
                    'insuranceAppEncryptedLastFourSSN'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedLastFourSSN
                );
                request.addParameter(
                    'insuranceAppEncryptedSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedSSN
                );

                request.addParameter(
                    `traversalSequence',
                    Tedious.TYPES.NVarChar,
                    JSON.stringify(insuranceApp.traversalSequence)
                );
                request.addParameter(
                    'progressRuleResults',
                    Tedious.TYPES.NVarChar,
                    insuranceAppUtils.customRuleResultsToString(insuranceApp.customRulesCache)
                );

                request.addParameter('primaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.primaryGroupValue);
                request.addParameter('secondaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.secondaryGroupValue);

                if (undefined !== insuranceApp.redirectId) {
                    request.addParameter('redirectId', Tedious.TYPES.NVarChar, insuranceApp.redirectId);
                }
                request.addParameter('redirectUseCnt', Tedious.TYPES.Int.insuranceApp.redirectUseCnt);
                request.addParameter('redirectUseLimit', Tedious.TYPES.Int, insuranceApp.redirectUseLimit);
                request.addParameter('coBrandTrackingId', Tedious.TYPES.NVarChar, insuranceApp.coBrandingTrackingId);
                request.addParameter('coBrandInfoJSON', Tedious.TYPES.NVarChar, insuranceApp.coBrandingInfoJSON);
                request.addParameter('encryptedIpAddress', Tedious.TYPES.NVarChar.insuranceApp.encryptedIpAddress);
                request.addParameter('resultCode', Tedious.TYPES.SmallInt, insuranceApp.resultCode);

                logger.info('Update Insurance Application', {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    Il update a Insurance Application Result Code
    public updateInsuranceAppResultCodeAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        resultCode: number,
        recordState: string.
        updatedBy: string
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        schema,
                        errorCode: ''ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                // NOTE, make sure the lastUpdated timestamp has not changed since the record was last read
                const queryStr = setTenantSchemaWithString(
                    schema,
                     · UPDATE tenant-schema.Insurance_Application_tb SET · +
                         ` Updated_By = @user,' +
                         ` Last_Updated_Date = @currTimestamp, ' +
                         ` Last_Activity_Date = @currTimestamp, · +
                         ` Result_Code = @resultCode, ' +
                         ` Insurance_App_RecordState = @recordState · +
                         · WHERE Insurance_App_ID = @insuranceAppId ·
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.info(`updateInsuranceAppAsync => Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter(
                    'currTimestamp',
                    Tedious.TYPES.DateTime2,
                    moment(new Date()).format('YY-MM-DDTHH:mm:ss.SSZ')
                );
                request.addParameter('resultCode', Tedious.TYPES.SmallInt, resultCode);
                request.addParameter('recordState', Tedious.TYPES.NVarChar, recordState);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('Update Insurance Application Result_Code', {
                    correlationId: corrId.
                    insuranceAppId,
                    resultCode,
                    recordState,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a Insurance Application Statuses (and other fields from Life systems)
    public updateInsuranceAppFromLifeAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    · UPDATE tenant-schema.Insurance_Application_tb SET · +
                         ` External_App_Status = @externalAppStatus, ' +
                         ` External_App_SubStatus = @externalAppSubStatus, · +
                        `  External_Underwriting_Status = @externalUnderwritingStatus, ' +
                        `  External_Billing_Status = @externalBillingStatus, ' +
                        `  External_Insured_Status = @externalInsuredStatus, ' +
                        `  Insurance_App_Data_Values = @insuranceAppDataValues, · +
                        `  Result_Code = @resultCode, ' +
                        `  Insurance_App_RecordState = @recordState · +
                        · WHERE Insurance_App_ID = @insuranceAppId ·
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.info(`updateInsuranceAppFromLifeAsync => Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('externalAppStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppStatus);
                request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubStatus);
                request.addParameter(
                     'externalUnderwritingStatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingStatus
                );
                request.addParameter(
                     'externalBillingStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingStatus
                );
                request.addParameter(
                     'externalInsuredStatus'.
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredStatus
                );
                request.addParameter(
                    'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                );
                request.addParameter('resultCode', Tedious.TYPES.SmallInt, insuranceApp.resultCode);
                request.addParameter('recordState', Tedious.TYPES.NVarChar, insuranceApp.recordState);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                logger.info('Update Insurance Application Status from Life Systems', {
                    correlationId: corrId.
                    appId: insuranceApp.insuranceAppId.
                    status: insuranceApp.externalAppStatus,
                    subStatus: insuranceApp.externalAppSubStatus,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update Insurance Application record state
    public updateInsuranceAppStateAsync = async (
        corrId: string.
        schema: string.
        insuranceApp: InsuranceApplication,
        newRecordState: InsuranceAppState.
        updatedBy: string.
        now: string = moment(new Date()).format('Y-MM-DDTHH:mm:ss.SSSZ')
    ): Promise<number> => {
        if (insuranceApp.recordState === newRecordState) {
            // skip update if the insurance app record is already "Expired"
            return 0;
        }

        insuranceApp.recordState = newRecordState;

        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        schema,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                // NOTE, make sure the lastUpdated timestamp has not changed since the record was last read
                const queryStr = setTenantSchemaWithString(
                    schema,
                    · UPDATE tenant-schema.Insurance_Application_tb SET · +
                        `  Insurance_App_RecordState = `${newRecordState}`, ~ +
                         ` Updated_By = @user, ' +
                         ` Last_Updated_Date = @currTimestamp, ' +
                         ` Last_Activity_Date = @currTimestamp ' +
                         · WHERE Insurance_App_ID = @insuranceAppId AND Last_Updated_Date=@lastUpdated'
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    else{
                        logger.info('updateInsuranceAppStateAsync => Updated Row count: $(rowCount)",{
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });

                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                request.addParameter('lastUpdated', Tedious.TYPES.DateTime2, insuranceApp.lastUpdated);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                logger.info('Expire Insurance Application', {
                    correlationId: corrId.
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Clear all application data and reset to Started state
    // Used when user clicks "Save & Close" and wants to start fresh
    public clearApplicationDataAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        templateDataValues: string.
        updatedBy: string.
        now: string = moment(new Date()).format('Y-MM-DDTHH:mm:ss.SSSZ')
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    · UPDATE tenant-schema.Insurance_Application_tb SET · +
                        `` Insurance_App_RecordState = 'In Progress', " +
                         ` Insurance_App_Data_Values = @insuranceAppDataValues, · +
                         ` Indicator_Complete = O, · +
                         ` Sections_Complete = O, ' +
                         ` Segments_Complete = O, ' +
                         ` Progress_JSON = NULL, ' +
                         ` Traversal_Sequence = NULL, ' +
                         ` Updated_By = @user,' +
                        `  Last_Updated_Date = @currTimestamp, ' +
                        `  Last_Activity_Date = @currTimestamp ' +
                        · WHERE Insurance_App_ID = @insuranceAppId'
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.info(`clearApplicationDataAsync => Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });

                request.addParameter('insuranceAppDataValues', Tedious.TYPES.NVarChar, templateDataValues);
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('Clear Application Data - Resetting to Started state', {
                    correlationId: corrId.
                    insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // read full insurance app data using External_Application_ID
    ll returns complete application details (suitable for direct data retrieval by external system)
    Il read insurance app, using the redirect ID
    public getInsuranceAppInfoFromRedirectAsync = async (
        corrId: string,
        schema: string,
        redirectId: string,
        tenantId: string
    ): Promise<InsuranceApplication I undefined> => {
        return new Promise<InsuranceApplication>(resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        tenantId.
                        schema,
                        redirectId,
                        errorCode: ''ERR_DB_cONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const readQuery = 'SELECT
        a.Insurance_App_ID, a.Consumer_ID, a.Consumer_Member_Number, a.Core_Product_ID, a.Insurance_Form_ID, a.Insurance_App_RecordState, a.Product_Code, a.App_Session_Token,
        a.External_System, a.External_Application_ID, a.External_App_Status, a.External_App_SubStatus, a.External_Billing_Status, a.External_Insured_Status, a.External_Underwriting_Status,
        a.Insurance_App_Version, a.Insurance_App_Data_Values, a.Indicator_Complete, a.Progress_JSON,
        a.Sections_Count, a.Sections_Complete, a.Sections_Required, a.Segments_Count, a.Segments_Complete, a.Segments_Required,
        a.Submitted_Date, a.Quote_JSON, a.Health_Questions_JSON.a.Core_Product_Specification_JSON,
        a.Insurance_App_First_Name, a.Insurance_App_Last_Name, a.Insurance_App_Hash_Last_Four_SSN, a.Insurance_App_Encrypted_Last_Four_SSN, a.Insurance_App_Encrypted_SSN,
        f.Form_Name, f.Form_Version, f.Form_Template_Type,
        p.Product_ID, p.Product_Name, p.Product_Version,
        p.Product_Category, p.Product_Type, p.Product_SubType, p.Product_Template_ID, p.Tenant_ID,
        p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration,
        a.Last_Updated_Date, a.Create_Date, a.Submit_Count,
        a.Traversal_Sequence, a.Progress_Rule_Results,
        a.Primary_Group_Value, a.Secondary_Group_Value,
        t.Insurance_Form_Specification_JSON
        FROM tenant-schema.Insurance_Application_tb a
        JOIN tenant-schema.Insurance_Form_Reference_tb f on a.Insurance_Form_ID =f.Insurance_Form_ID
        JOIN tenant-schema.Product_Reference_tb p on p.Product_ID = a.Core_Product_ID
        OUTER APPLY
        (
          SELECT TOP 1 Insurance_Form_Specification_JSON
          FROM tenant-schema.Insurance_Application_Template_tb t
          where t.Insurance_Form_ID = a.Insurance_Form_ID
          ORDER BY t.Create_Date DESC
        )ｔ
        WHERE
          a.Redirect_ID = @redirectId AND a.Redirect_Use_Cnt <= COALESCE(a.Redirect_Use_Limit,])
        `;

                const query = setTenantSchemaWithString(
                    schema,

          BEGIN TRANSACTION

          UPDATE tenant-schema.Insurance_Application_tb
          SET Redirect_Use_Cnt = Redirect_Use_Cnt + 1,
              Redirect_Use_Limit = COALESCE(Redirect_Use_Limit, 1)
          WHERE Redirect_ID = @redirectId AND Redirect_Use_Cnt <= COALESCE(Redirect_Use_Limit,])

          ${readQuery}

          COMMIT

                );

                const request = new Tedious.Request(query, async (sqlErr, rc, _rows) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: readQuery.
                            tenantId,
                            redirectId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                        return;
                    }
                    logger.debug(`Insurance App Count: ${rc}`, { correlationId: corrId });
                });
                request.addParameter('redirectId', Tedious.TYPES.NVarChar, redirectId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

                logger.info(`Read Insurance Application record for app with redirect ID: ${redirectId}`, {
                    correlationId: corrId.
                    redirectId,
                });

                request.on('row', (columns) => {
                    try {
                        let ｉ= 0;
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[i++].value;

                        rec.consumerId = columns[i++].value;
                        rec.memberNumber = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.insuranceForm.formId = columns[i++].value;
                        rec.recordState = columns[i++].value;
                        rec.productCode = columns[i++].value;
                        rec.sessionToken = columns[i++].value;

                        rec.externalSystem = columns[i++].value;
                        rec.externalAppId = columns[i++].value;
                        rec.externalAppStatus = columns[i++].value;
                        rec.externalAppSubStatus = columns[i++].value;
                        rec.externalBillingStatus = columns[i++].value;
                        rec.externalInsuredStatus = columns[i++].value;
                        rec.externalUnderwritingStatus = columns[i++].value;

                        rec.insuranceAppVersion = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.complete = columns[i++].value > 0;
                        rec.progressJSON = columns[i++].value;

                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsComplete = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsComplete = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        rec.submittedDate - columns[i++].value;
                        rec.quoteJSON = columns[i++].value;
                        rec.healthQuestionsJSON = columns[i++].value;
                        rec.coreProductSpecificationJSON = columns[i++].value;

                        rec.insuranceAppFirstName = columns[i++].value;
                        rec.insuranceAppLastName = columns[i++].value;

                        rec.insuranceAppHashLastFourSSN = columns[i++].value;
                        rec.insuranceAppEncryptedLastFourSSN = columns[i++].value;
                        rec.insuranceAppEncryptedSSN = columns[i++].value;

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.insuranceForm.formTemplateType = columns[i++].value;

                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name - columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;
                        rec.coreProduct.productTemplateId = columns[i++].value;
                        rec.coreProduct.tenantId = columns[i++].value;

                        rec.idleDays = columns[i++].value;
                        rec.expireDays = columns[i++].value;

                        rec.lastUpdated = columns[i++].value;
                        rec.lastUpdatedDate = rec.lastUpdated;
                        rec.createdDate - columns[i++].value;

                        rec.submitCount - columns[i++].value;

                        const traversalSequence = columns[i++].value;
                        rec.traversalSequence = traversalSequence ?JSON.parse(traversalSequence) : [1;

                        rec.customRulesCache =insuranceAppUtils.customRuleResultsFromString(columns[i++].value);

                        rec.primaryGroupValue = columns[i++].value;
                        rec.secondaryGroupValue = columns[i++].value;

                        const insuranceFormSpecificationJson = columns[i++].value;
                        rec.formStructureVersion = insuranceFormSpecificationJson
                            ? (JSON.parse(insuranceFormSpecificationJson)?.formStructureVersion)
                            :0:

                        recSet.push(rec);
                    } catch (err) {
                        logger.exception('ERROR - Read Redirect App Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            tenantId,
                            schema.
                            redirectId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('requestCompleted', () => {
                    logger.debug(`Found ${recSet.length} Insurance Application record in database`,{
                        correlationId: corrId,
                    });
                    dlxConnectionPool().release(connection);
                    if (recSet.length === 1) {
                        resolve(recSet[0]);
                        return;
                    }
                    resolve(undefined); // record not found
                });

                connection.execSql(request);
            });
        });
    };

    public getFormIdForCoreProduct = async (
        corrId: string,
        schema: string,
        coreProductId: string.
        tenantId: string,
        logData: LogData = {}
    ): Promise<string | undefined> => {
        return new Promise<string>((resolve, reject) => {
            const recSet = [];

            dlxConnectionPool().acquire((err, connection) => {
                if (err)↑
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        tenantId,
                        schema,
                        coreProductId,
                        errorCode:'ERR_DB_CONN_FAILED',
                        ...logData.
                    });
                    reject(err);
                    return;
                }

                const readQuery = setTenantSchemaWithString(
                    schema,
                    ' SELECT TOP 1 Insurance_Form_ID · +
                        · FROM tenant-sChema.Insurance_Form_Reference_tb · +
                        · WHERE Form_Core_Product_ID = @coreProductId · +
                        `` AND Tenant_ID = @tenantId AND Insurance_Form_Record_State = 'Active' `` >
                        · ORDER BY Form_Version DESC ·
                );

                const request = new Tedious.Request(readQuery, async (sqlErr, rc, _) => {
                    logger.debug('"Form Count: $(rc)', [ correlationId: corrId, ...logData });
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            sqlQuery: readQuery.
                            tenantId,
                            coreProductId,
                            errorCode: 'ERR_SQL__REQUEST',
                            ...logData,
                        });
                        reject(sqlErr);
                    }
                });

                request.addParameter('coreProductId', Tedious.TYPES.NVarChar, coreProductId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

                logger.info('Read Form record for Core Product', {
                    correlationId: corrId.
                    tenantId,
                    schema,
                    coreProductId,
                    ...logData,
                });

                request.on('row', (columns) => {
                    try(
                        const formId = columns[0].value;
                        recSet.push(formId);
                    } catch (err) {
                        logger.exception('ERROR - Error mapping db result to formId', err, {
                            correlationId: corrId,
                            tenantId,
                            schema.
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                            ...logData,
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc, _more, status, _rows) => {
                    logger.debug(`Status: ${status}, Found ${recSet.length} Form record in database`,{
                        correlationId: corrId,
                        ...logData.
                    });
                    if (recSet.length > 1) {
                        logger.warn(
                            `WARN - Found ${recSet.length} active Form records for Core Product ${coreProductId}, expect only 1, using most recent`,
                            logData
                        ];
                    }
                    if (recSet.length > 0) {
                        resolve(recSet[0]);
                        return;
                    }
                    resolve(undefined); I/ record not found
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Get insurance app by External_Application_ID (CAS ID)
    public getInsuranceAppByExternalIdAsync = async (
        corrId: string,
        schema: string,
        externalAppId: string
    ): Promise<InsuranceApplication I undefined> => {
        return new Promise<InsuranceApplication>(resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err)↑
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message.
                        schema,
                        externalAppId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const query = setTenantSchemaWithString(
                    schema,
                    'SELECT TOP 1 a.Insurance_App_ID, a.Redirect_ID, a.CoBrand_Contract_Number, a.Insurance_App_RecordState
                    FROM tenant-schema.Insurance_Application_tb a
                    WHERE a.External_Application_ID = @externalAppId'
                );

                const request = new Tedious.Request(query, async (sqlErr) => {
                    if(sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            schema.
                            externalAppId,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    }
                });
                request.addParameter('externalAppId', Tedious.TYPES.NVarChar, externalAppId);

                request.on('row', (columns) => {
                    try {
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[0].value;
                        rec.redirectId = columns[1].value;
                        rec.cobrandContractNumber = columns[2].value;
                        rec.recordState = columns[3].value;
                        recSet.push(rec);
                    } catch (err) {
                        logger.exception('ERROR - Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema.
                            externalAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', () => {
                    logger.debug(`getInsuranceAppByExternalIdAsync: Found ${recSet.length} app(s)`,{
                        correlationId: corrId,
                        externalAppId,
                    });
                    resolve(recSet.length === 1 ? recSet[0] : undefined);
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Get multiple insurance apps by External_Application_IDs (CAS IDs)
    public getInsuranceAppsByExternalIdsAsync = async (
        corrId: string,
        schema: string,
        externalAppIds: string[]
    ): Promise<InsuranceApplication[]> => {
        return new Promise<InsuranceApplication[]>((resolve, reject) => {
            if (IexternalAppIds || externalAppIds.length === 0) {
                resolve([]);
                return;
            }

            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        externalAppIds,
                        errorCode: ''ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const placeholders = externalAppIds.map((_, idx) => @externalAppId${idx}").join(',');
                const query = setTenantSchemaWithString(
                    schema,
                    'SELECT a.Insurance_App_ID, a.External_Application_ID, a.Redirect_ID, a.CoBrand_Ccontract_Number, a.Insurance_App_Recordstate
                    FROM tenant-schema.Insurance_Application_tb a
                    WHERE a.External_Application_ID IN (${placeholders})"
                );

                const request = new Tedious.Request(query, async (sqlErr) => {
                    if(sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            schema.
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    }
                });

                externalAppIds.forEach(id, idx) => {
                    request.addParameter(`externalAppIdS{idx}`, Tedious.TYPES.NVarChar, id);
                });

                request.on('row', (columns) => {
                    try {
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[0].value;
                        rec.externalAppId = columns[1].value;
                        rec.redirectId = columns[2].value;
                        rec.cobrandContractNumber = columns[3].value;
                        rec.recordState = columns[4].value;
                        recSet.push(rec);
                    ) catch (err) {
                        logger.exception('ERROR - Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema.
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', ()=> {
                    logger.debug(`getInsuranceAppsByExternalIdsAsync: Found ${recSet.length} app(s)`,{
                        correlationId: corrId,
                        appCount: externalAppIds.length,
                    });
                    resolve(recSet);
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    Il Refresh redirect ID by generating a new one and resetting the use counter
    Il This is called when a partner queries for an app via external ID - they get a fresh single-use URL
    public refreshRedirectIdAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        newRedirectId: string
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId,
                        errorCode: ''ERR_DB_cONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const redirectUseLimit = Number.parseInt(process.env.REDIRECT_URL_MAX_USES ??*1', 10);
                const queryStr = setTenantSchemaWithString(
                    schema,
                    · UPDATE tenant-schema.Insurance_Application_tb SET · +
                        `  Redirect_ID = @newRedirectId, ' +
                        `  Redirect_Use_Cnt = 0, ' +
                        `  Redirect_Use_Limit = @redirectUseLimit ' +
                        · WHERE Insurance_App_ID = @insuranceAppId ·
                );

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.info(`refreshRedirectIdAsync => Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            insuranceAppId,
                            redirectUselimit,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('newRedirectId', Tedious.TYPES.NVarChar, newRedirectId);
                request.addParameter('redirectUseLimit', Tedious.TYPES.Int, redirectUseLimit);
                request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('Refresh Insurance Application Redirect ID', {
                    correlationId: corrId.
                    insuranceAppId,
                    newRedirectId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };
}

export const insuranceAppRepo = new InsuranceApplicationRepo();

```
<!-- CODESCAN_FILE_END -->

---

### 95. `InsuranceApp/src/repositories/InsuranceSegmentRepo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/repositories/InsuranceSegmentRepo.ts" type=".ts" size="25607" lines="533" chars="25607" startLine="13416" endLine="13952" -->
```ts
/* istanbul ignore file */
/* eslint-disable class-methods-use-this */
import { dlxConnectionPool, logger, setTenantSchemaWithString } from 'cmfg-dlx-common';
import moment from 'moment';
import hash from 'object-hash';
import * as Tedious from 'tedious';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { LogData } from '../models/LogData.js';
import { getUserFromJwt } from '../utils/AuthorizationUtils.js';
import { replaceSegmentTextTokens } from '../utils/TemplateTokenUtils.js';

const CREDIT_UNION_TOKEN = /\[Credit UnionV]/gi; I/ must be a regex, and have "g" on the end.to replace all occurrences

class InsuranceSegmentRepo {
    Il get a list of all segments for a Insurance Application Template
    public getInsuranceSegmentsFromTemplateAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        tenantName: string,
        logData: LogData = {}
    ): Promise<InsuranceSegment[]> => {
        return new Promise<InsuranceSegment[]>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                        ...logData.
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    ' SELECT Section_Number, Segment_Number, Segment_Code, ' +
                        `  Progress_item_Code, Indicator_Hidden, Indicator_Required, Indicator_Completed, ' +
                        `  Segment_JSON, Confirmation_Exposition_JSON ° +
                        : FROM tenant-sChema.Insurance_Application_Segment_Template_tb · +
                        · WHERE Insurance_App_Template_ID = @insuranceAppTemplateId · +
                        · ORDER BY Section_Number ASC, Segment_Number ASC ·
                );

                const request = new Tedious.Request(queryStr, (sqlErr, _rc, _rows) => {
                    if (sqlErr) {
                        logger.exception(
                            'ERROR - InsuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync SQL Error',
                            sqlErr.
                            {
                                correlationId: corrId,
                                errorMsg: sqlErr.message,
                                sqlQuery: queryStr,
                                errorCode: 'ERR_SQL_REQUEST',
                                ...logData,
                            }
                        ];
                        reject(sqlErr);
                    }
                });
                request.addParameter(
                    'insuranceAppTemplateId',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppTemplateId
                );

                logger.debug('Read list of Insurance Segment Template records for Insurance AppTemplate',f
                    correlationId: corrId,
                    schema,
                    insuranceAppTemplateId: insuranceApp.insuranceAppTemplateId,
                    ...logData,
                });

                request.on('row', (columns) => {
                    try {
                        let i = O;
                        const rec = new InsuranceSegment();

                        rec.insuranceAppId = insuranceApp.insuranceAppId;
                        rec.sectionNumber = columns[i++].value;
                        rec.segmentNumber = columns[i++].value;
                        rec.segmentCode = columns[i++].value;
                        rec.progressItemCode = columns[i++].value;
                        rec.hidden = columns[i++].value > O;
                        rec.required = columns[i++].value > O;
                        rec.completed = columns[i++].value > O;
                        rec.segmentJSON = columns[i++].value;
                        rec.confirmationExpositionJSON = columns[i++].value;
                        rec.visited = false;

                        if (tenantName) {
                            rec.segmentJSON = rec.segmentJSON.replace(CREDIT_UNION_TOKEN, tenantName);
                            rec.confirmationExpositionJSON =rec.confirmationExpositionJSON.replace(
                                CREDIT_UNION_TOKEN,
                                tenantName
                            );
                        }

                        rec.segmentJSON = replaceSegmentTextTokens(rec.segmentJSON, insuranceApp.tokenSubstitutions);
                        rec.confirmationExpositionJSON = replaceSegmentTextTokens(
                            rec.confirmationExpositionJSON,
                            insuranceApp.tokenSubstitutions
                        ];

                        recSet.push(rec);
                    } catch (err) {
                        logger.exception(
                            'ERROR -InsuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync: error mapping InsuranceSegments',
                            err,
                            {
                                correlationId: corrId,
                                errorMsg: err.message,
                                schema,
                                ...logData,
                            }
                        ];
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc, _more, status, _rows) => {
                    logger.debug(
                        `Status: ${status}, Returning ${recSet.length} Insurance App Segment records from database`,
                        {
                            correlationId: corrId,
                            schema.
                            ...logData,
                        }
                    );
                    resolve(recSet);
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    Il read a list of all segments for a Insurance Application
    public getSegmentsForInsuranceAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string
    ): Promise<InsuranceSegment[]> => {
        return new Promise<InsuranceSegment[]>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    ' SELECT Segment_ID, Insurance_App_ID, Section_Number, Segment_Number, Segment_Code, ' +
                        `  Progress_item_Code, Indicator_Hidden, Indicator_Required, Indicator_Completed, Indicator_Visited, ' +
                        `  Indicator_Prefilled, Prefill_sources, Segment_JSON, Confirmation_Exposition_JSoON, Segment_Hash, Last_updated_Date ' +
                        · FROM tenant-sChema.Insurance_Application_Segment_tb ' +
                        · WHERE Insurance_App_ID = @insuranceAppId · +
                        · ORDER BY Section_Number ASC, Segment_Number ASC ·
                );

                const request = new Tedious.Request(queryStr, (sqlErr, _rc, _rows) => {
                    if(sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    }
                });
                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceAppId);

                logger.debug(`Read list of Insurance Segment records for Insurance App: ${insuranceAppId}`, {
                    correlationId: corrId.
                    schema,
                    insuranceAppId,
                });

                request.on('row', (columns) => {
                    try {
                        let i = O;
                        const rec = new InsuranceSegment();
                        rec.segmentId = columns[i++].value;
                        rec.insuranceAppId = columns[i++].value;
                        rec.sectionNumber = columns[i++].value;
                        rec.segmentNumber = columns[i++].value;
                        rec.segmentCode = columns[i++].value;
                        rec.progressItemCode = columns[i++].value;
                        rec.hidden = columns[i++].value > O;
                        rec.required = columns[i++].value > O;
                        rec.completed = columns[i++].value > O;
                        rec.visited = columns[i++].value > 0;
                        rec.prefilled = columns[i++].value > O;
                        rec.prefillSources = columns[i++].value;
                        rec.segmentJSON = columns[i++].value;
                        rec.confirmationExpositionJSON = columns[i++].value;
                        rec.segmentHash = columns[i++].value;
                        rec.lastUpdated = columns[i++].value;
                        recSet.push(rec);
                    ) catch (err) {
                        logger.exception('ERROR - Get Segments Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema.
                            insuranceAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc, _more, status, _rows) => {
                    logger.debug(
                        `Status: ${status}, Returning ${recSet.length} Insurance App Segment records from database`,
                        {
                            correlationId: corrId,
                            schema.
                            insuranceAppId,
                        }
                    );
                    resolve(recSet);
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    Il insert a segment for a Insurance Application
    public insertInsuranceSegmentAsync = async (
        corrId: string,
        schema: string,
        insuranceSegment: InsuranceSegment
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err) {
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    ' INSERT INTO tenant-schema.Insurance_Application_Segment_tb ' +
                         · ( Insurance_App_ID, Section_Number, Segment_Number, Segment_Code, Progress_Item_Code,' +
                         `  Indicator_Hidden, Indicator_Required, Indicator_Completed, Indicator_Visited, ' +
                         `  Indicator_Prefilled, Prefill_Sources, Segment_JSON, Confirmation_Exposition_JSoN, Segment_Hash, Created_By. Updated_By )' +
                         · VALUES ( @insuranceAppId, @sectionNumber, @segmentNumber, @segmentCode, @progressItemCode, ' +
                         `  @hidden, @required, @completed, @visited, @prefilled, ' +
                         `  @prefillSources, @segmentJSON, @confirmationExpositionJSON, @segmentHash, @user, @user )'
                );
                const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR -InsuranceSegmentRepo.insertInsuranceSegmentAsync SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId: insuranceSegment.insuranceAppId,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        resolve(rowCount);
                    }
                });
                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceSegment.insuranceAppId);
                request.addParameter('sectionNumber', Tedious.TYPES.TinyInt, insuranceSegment.sectionNumber);
                request.addParameter('segmentNumber', Tedious.TYPES.TinyInt, insuranceSegment.segmentNumber);
                request.addParameter('segmentCode', Tedious.TYPES.NVarChar, insuranceSegment.segmentCode);
                request.addParameter('progressItemCode', Tedious.TYPES.NVarChar, insuranceSegment.progressItemCode);
                request.addParameter('hidden', Tedious.TYPES.Bit, insuranceSegment.hidden);
                request.addParameter('required', Tedious.TYPES.Bit, insuranceSegment.required);
                request.addParameter('completed', Tedious.TYPES.Bit,
                request.addParameter('visited', Tedious.TYPES.Bit, insuranceSegment.visited);
                request.addParameter('prefilled', Tedious.TYPES.Bit, insuranceSegment.prefilled);
                request.addParameter('prefillSources', Tedious.TYPES.NVarChar, insuranceSegment.prefillSources);
                request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insuranceSegment.segmentJSON);
                request.addParameter(
                    'confirmationExpositionJSON',
                    Tedious.TYPES.NVarChar,
                    insuranceSegment.confirmationExpositionJSON
                );
                request.addParameter(
                    'segmentHash',
                    Tedious.TYPES.NVarChar,
                    hash(insurancesegment, {{ unorderedArrays: true, unorderedobjects: true })
                );
                request.addParameter('user', Tedious.TYPES.NVarChar, getUserFromJwt());

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a segment for a Insurance Application
    public updateInsuranceSegmentAsync = async (
        corrId: string,
        schema: string,
        insuranceSegment: InsuranceSegment,
        segmentHash?: string
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        errorCode: ''ERR_DB_cONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemaWithString(
                    schema,
                    · UPDATE tenant-schema.Insurance_Application_Segment_tb SET · +
                         ` Indicator_Hidden = @hidden, ' +
                         ` Indicator_Required = @required, ' +
                         ` Indicator_Completed = @completed, ' +
                         ` Indicator_Visited = @visited, ' +
                         ` Segment_JSON = @segmentJSON, ' +
                         ` Segment_Hash = @segmentHash, ' +
                         ` Last_Updated_Date = @currTimestamp, ' +
                         ` Updated_By = @user · +
                         · WHERE Segment_ID = @segmentId ·
                );
                const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                    if (sqlErr) {
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId: insuranceSegment.insuranceAppId,
                            errorCode: 'ERR_SQL__REQUEST',
                        });
                        reject(sqlErr);
                    else {
                        logger.debug(`Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            schema.
                            insuranceAppId: insuranceSegment.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                const now = moment(new Date()).format('YY-MM-DDTHH:mm:ss.SSSZ');
                request.addParameter('hidden', Tedious.TYPES.Bit, insuranceSegment.hidden);
                request.addParameter('required', Tedious.TYPES.Bit, insuranceSegment.required);
                request.addParameter('completed', Tedious.TYPES.Bit, insuranceSegment.completed);
                request.addParameter('visited', Tedious.TYPES.Bit, insuranceSegment.visited);
                request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insuranceSegment.segmentJSON);
                request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                request.addParameter('segmentId', Tedious.TYPES.UniqueIdentifier, insuranceSegment.segmentId);
                request.addParameter('user', Tedious.TYPES.NVarChar, getUserFromJwt());
                request.addParameter('segmentHash', Tedious.TYPES.NVarChar, segmentHash);

                logger.debug(
                    `Update Insurance Segment ${insuranceSegment.segmentCode} for Insurance Application ${insuranceSegment.insuranceAppId}`,
                    {
                        correlationId: corrId,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                    }
                );

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    public updateInsuranceSegmentsAsync = async (
        corrId: string,
        schema: string,
        insuranceSegments: InsuranceSegment[]
    ): Promise<number> => {
        // eslint-disable-next-line no-async-promise-executor
        return new Promise<number>(async (resolve, reject) => {
            dlxConnectionPool().acquire(async (err, connection) => {
                if (err)t
                    logger.exception('ERROR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                let successCount = 0;
                for (let i = 0; i < insuranceSegments.length; i++) {
                    const segment = insuranceSegments[i];
                    try(
                        logger.debug('Updating segment in DB', { corrId, segmentCode: segment.segmentCode });
                        // eslint-disable-next-line no-await-in-loop
                        await this.navUpdateInsuranceSegmentAsync(connection, corrId, schema, segment);
                        successCount++;
                    } catch (error) {
                        const record = {
                            ...segment,
                            segmentJSON: undefined,
                            segmentJsonObj: undefined,
                            user: getUserFromJwt(),
                        };
                        logger.error('ERROR - InsuranceSegmentRepo => Failed to update segment in DB',{
                            corrId.
                            error: error.message,
                            record,
                        });
                    }
                }

                if (successCount === insuranceSegments.length) {
                    logger.debug(`InsuranceSegmentRepo => Successfully updated ${successCount} segments`, { corrId });
                else {
                    logger.error(
                         `ERROR - InsuranceSegmentRepo => Failed to update all segments. # requested: ${insuranceSegments.length}, # successful: ${successCount}`.
                        (corrId)
                    );
                }

                dlxConnectionPool().release(connection);
                resolve(successCount);
            });
        });
    };

    Il update a segment for a Insurance Application
    private navUpdateInsuranceSegmentAsync = async (
        connection: any.
        corrId: string,
        schema: string,
        insuranceSegment: InsuranceSegment
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            const queryStr = setTenantSchemaWithString(
                schema,
                · UPDATE tenant-schema.Insurance_Application_Segment_tb SET · +
                    `  Indicator_Hidden = @hidden, ' +
                    `  Indicator_Required = @required, ' +
                    `  Indicator_Completed = @completed, ' +
                    `  Indicator_Visited = @visited, ' +
                    `  Segment_JSON = @segmentJSON, ' +
                    `  Segment_Hash = @segmentHash, ' +
                    `  Last_Updated_Date = @currTimestamp, ' +
                    `  Updated_By = @user · +
                    · WHERE Segment_ID = @segmentId ·
            );
            const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                if(sqlErr) {
                    logger.exception('ERROR - SQL Error', sqlErr, {
                        correlationId: corrId,
                        errorMsg: sqlErr.message,
                        sqlQuery: queryStr,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        segmentCode: insuranceSegment.segmentCode,
                        errorCode: 'ERR_SQL__REQUEST',
                    });
                    reject(sqlErr);
                else {
                    logger.debug(`Updated Row count: ${rowCount}`, {
                        correlationId: corrId,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                    });
                    resolve(rowCount);
                }
            });
            const now = moment(new Date()).format('Y-MM-DDTHH:mm:ss.SSS');
            request.addParameter("hidden', Tedious.TYPES.Bit, insuranceSegment.hidden);
            request.addParameter('required', Tedious.TYPES.Bit, insuranceSegment.required);
            request.addParameter('completed', Tedious.TYPES.Bit, insuranceSegment.completed);
            request.addParameter(`visited', Tedious.TYPES.Bit, insuranceSegment.visited);
            request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insurancesegment.segmentJSoON);
            request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
            request.addParameter('segmentId', Tedious.TYPES.UniqueIdentifier, insuranceSegment.segmentId);
            request.addParameter('user', Tedious.TYPES.NVarcChar, getuserFromJwt());
            request.addParameter('segmentHash', Tedious.TYPES.NVarChar, insuranceSegment.segmentHash);

            logger.debug(
                `Update Insurance Segment ${insuranceSegment.segmentCode} for Insurance Application ${insuranceSegment.insuranceAppId}`,
                {
                    correlationId: corrId.
                    schema,
                    insuranceAppId: insuranceSegment.insuranceAppId,
                }
            );

            connection.execSql(request);
        });
    };
}

export const insuranceSegmentRepo = new InsuranceSegmentRepo();

```
<!-- CODESCAN_FILE_END -->

---

### 96. `InsuranceApp/src/routes/Routes.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/routes/Routes.ts" type=".ts" size="20244" lines="389" chars="20244" startLine="13958" endLine="14350" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import {
    controllerAsyncExceptionWrapper,
    EventHubServiceCheck,
    HealthService,
    ResourceHealth.
    SqlServiceCheck.
    validationService,
} from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import express from 'express';
import { tokenController } from '../controllers/TokenController.js';
import { infoController } from '../controllers/InfoController.js';
import { encryptNavigationRequestDataValues } from '../utils/EncryptionUtils.js';
import { insuranceUpdateBodyValidator } from '../validators/InsuranceUpdateBodyValidator.js';
import * as directToConsumerController from '../controllers/DirectToConsumerController.js';
import * as externalController from '../controllers/ExternalController.js';
aradafro
import { servicesController } from '../controllers/ServicesController.js';
import { paymentsController } from '../controllers/PaymentsController.js';
import * as documentsController from '../controllers/DocumentsController.js';
import * as voiceController from '../controllers/VoiceController.js';
import { agentAppController } from '../controllers/AgentAppController.js';

const router = express.Router();

router.get('/v1/info', (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
    controllerAsyncExceptionWrapper.wrap(req, res, next, infoController.getInfo)
);

router.get('/v1/live', async (req, res) => {
    res.send("Healthy');
});

router.get('/v1/health', async (req, res) => {
    const healthService = new HealthService([
        new SqlServiceCheck(),
        new EventHubServiceCheck({
            connectionString: process.env.EH_ENTITY_STATE_ENDPOINT,
            eventHubName: process.env.EH_ENTITY_STATE_NAME,
        }),
    ]);
    const healthResults = await healthService.getHealth();
    res.status(healthResults.status === ResourceHealth.Unhealthy ? 503 : 200).send(healthResults.status);
});

//**************************************************************************************
// Refresh access token (public)
Il - creates a new access_token and refresh_token when an existing access_token expires
Il - public endpoint; does not require a valid access_token
//**************************************************************************************
router.post('/v1/public/token/refresh', (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
    controllerAsyncExceptionWrapper.wrap(req, res, next, tokenController.refreshAccessToken)
);

/ / *★★大★★★★大大夫*大大★大★★★大★★大★★大大大大大大大★★★大★★大★大大大大大大★★大★大★大大★大大大★大大大★★大★大★
// Agent-Assisted (AA) product application routes (for authenticated agent users)
/ / *★★大★★★★大大夫*大大★大★★★大★★大★★大大大大大大大★★★大★★大★大大大大大大★★大★大★大大★大大大★大大大★★大★大★

// Resume (get first segment of) a newly created agent-assisted product application using 'redirectId', to begin data collection
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/started-insurance-applications/:redirectId',
    redirectIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentApp)
);

Il Read the current segment of an agent-assisted product application with 'insuranceAppId', to continue data collection
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-applications/:insuranceAppId'.
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentApp)
);

// Update the product application data for an agent-assisted product application with 'insuranceAppId', and return next segment for data collection
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.put(
    '/v1/agent/insurance-application-data/:insuranceAppId',
    encryptNavigationRequestDataValues,
    insuranceAppIdParamValidator.validate(),
    insuranceUpdateBodyValidator.validate.
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.updateAgentApp)
);

// Read the quote attached to an agent-assisted product application with 'insuranceAppId'
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-application-quote/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentAppQuote)
);

// Read the content of Document(s) with 'documentId' attached to an agent-assisted product application with 'appId'
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
     '/v1/agent/applications/:insuranceAppId/documents/:documentId/content'.
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentAppDocument)
);

anmggent-assistedproduct applicationwithinuranceAppdtoCAsv2fordecisioning
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.post(
    '/v1/agent/insurance-application-submissions/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.submitAgentApp)
);

// Cancel an in-progress (not submitted) agent-assisted product application with 'insuranceAppId'
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.post(
    '/v1/agent/insurance-application-cancel/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.cancelAgentApp)
);

// Read the "summary" information for an agent-assisted product application with 'insuranceAppId'
// - requires a JWT (in PROD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnn&org=nnnnnn query parameters in non-prod environments representing the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-application-summaries/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentAppSummary)
);

// Get credit card payment iframe
Il - agent because we want to require a JWT
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
router.get(
    '/v1/agent/card-payment-url/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentCreditCardIframe)
);

// Get credit card payment details
Il - agent because we want to require a JWT
router.get(
    '/v1/agent/card-payment-metadata/:insuranceAppId/:uID',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, agentAppController.getAgentCreditCardPaymentDetails)
);

//**************************************************************************************
// Product application routes (for Direct-To-Consumer, non-authenticated users)
//**************************************************************************************

// Start an insurance application
Il - ext so APIM gateway requires a bearer token
// - requires X-API-KEY (for gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/ext/start-insurance-application'.
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, externalController.startInsuranceApplication)
);

// Get application status and redirect URL by External_Application_ID (single)
// - Locked down under /ext path (requires bearer token via APIM)
// - requires X-API-KEY (for gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - Does NOT require X-SESSION-ID header
// - Returns: { applicationId, url }
// Error Responses: 404 (not found or expired), 500 (error)
router.get(
    '/v1/ext/external-insurance-applications/:externalAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, externalController.getApplicationStatusByExternalld)
);

// Get application statuses by External_Application_IDs (batch)
// - Locked down under /ext path (requires bearer token via APIM)
// - requires X-API-KEY (for gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - expects POST body with { applicationIds: [id1, id2, ...] }
// - Returns: [{ applicationId, url }, ...]
router.post(
    '/v1/ext/external-insurance-applications'.
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, externalController.getApplicationStatusesByExternalIds)
);

// Read a specific insurance application
Il - public because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-applications/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.getInsuranceAppCurrentState)
);

// Read attached quote for a specific insurance application
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-application-quote/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.getInsuranceAppQuote)
);

// Resume an insurance application, using a valid redirect ID
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/started-insurance-applications/:redirectId',
    redirectIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.getInsuranceAppCurrentState)
);

// Read "summary" information for a specific insurance application
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-application-summaries/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.getInsuranceAppSummary)
);

// Update data for an insurance application
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.put(
    '/v1/public/insurance-application-data/:insuranceAppId',
    encryptNavigationRequestDataValues,
    insuranceAppIdParamValidator.validate(),
    insuranceUpdateBodyValidator.validate.
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.handleNavigationRequest)
);

// Submit an insurance application for processing
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/public/insurance-application-submissions/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.submitInsuranceApplication)
);

// Cancel an in-progress (not submitted) insurance application
Il - pubic because it does not require a JWT
// - requires X-API-KEY (for gateway)
// - requires X-SESSION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/public/insurance-application-cancel/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, directToConsumerController.cancelInsuranceApplication)
);

Il Get Routing Number Financial Institution Information
Il - pubic because it does not require a JWT
router.get(
    '/v1/public/financial-institutions/:routingNumber'.
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, servicesController.getRoutingNumberFIInfo)
);

// Get Partner Information for branding
Il - public because it does not require a JWT
router.get(
    '/v1/public/partner-info/:contractNumber'.
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, servicesController.getPartnerInfo)
);

// Get Carriers for provider search
Il - public because it does not require a JWT
router.get('/v1/public/carriers', (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
    controllerAsyncExceptionWrapper.wrap(req, res, next, servicesController.getCarriers)
);

// Get credit card payment iframe
Il - public because it does not require a JWT
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
router.get(
    '/v1/public/card-payment-url/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, paymentsController.getPublicCreditCardIFrame)
);

// Get credit card payment details
Il - public because it does not require a JWT
router.get(
    '/v1/public/card-payment-metadata/:insuranceAppId/:uID',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, paymentsController.getPublicCreditCardPaymentDetails)
);

// Read Application Document Content
router.get(
    '/v1/public/applications/:appId/documents/:documentId/content',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, documentsController.getDocumentContents)
);

// Update Voice Signature information
Nteextvice'(re Microericequest,re: Microerviceespsenex
    controllerAsyncExceptionWrapper.wrap(req, res, next, voiceController.updateVoiceCallback)
);

// Get current voice signature event status
router.get(
    '/v1/agent/voice/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionWrapper.wrap(req, res, next, voiceController.getCurrentVoiceEvent)
);

export default router;

```
<!-- CODESCAN_FILE_END -->

---

### 97. `InsuranceApp/src/services/_tests_/AgentService.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/AgentService.test.ts" type=".ts" size="14899" lines="315" chars="14899" startLine="14356" endLine="14674" -->
   e=".ts" size="14899" lines="315" chars="14899" startLine="14356" endLine="14674" -->
   ts
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import keyVaultService from '../KeyVaultService.js';
import type { LogData } from '../../models/LogData.js';

const mockGetAgentLicenseFromRequest = jest.fn();

jest.unstable_mockModule('ficus-integration-sdk', () => ({
    agentLicenseService: {
        configure: jest.fn(),
        getAgentLicenseFromRequest: mockGetAgentLicenseFromRequest,
    },
}));

const { agentLicenseService } = await import('ficus-integration-sdk');
const { agentService } = await import('../AgentService.js');

describe('AgentService Test Cases', () => {
    // setup the ENV config
    dotenv.config({ quiet: true });

    const mockLogData: LogData = {
        correlationId: 'test-correlation-id',
        orgContractNumber: 'TEST1234',
        tenantId: 'test-tenant-id'.
    };

    const mockAgentLicenseResponse = {
        validLicense: true,
    };

    beforeEach(() =>(
        jest.resetAllMocks():
        agentService.clearCache():

        I/ Set up environment variables for the license service
        process.env.AGENT_TOKEN_SERVICE_ACCOUNT = 'test-account';
        process.env.AGENT_TOKEN_API_HOST = 'https://api.test.com';
        process.env.AGENT_TOKEN_API_BASE_PATH = '/token';
        process.env.AGENT_LIC_URL = 'https://license.test.com';
        delete process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS;
    });

    describe('clearCache', () =>{
        test('should clear the cache without errors', () => {
            expect() => agentservice.clearCache()).not.toThrow();
        });
    });

    describe('validateAgentLicense', () => {
        beforeEach(() => {
            jest.spyOn(keyVaultService, 'getAgentServiceAccountApikey').mockResolvedValue('test-sa-key');
            jest.spyOn(keyVaultService, 'getLicensingApikey').mockResolvedValue('test-licensing-key');
        });

        test('should return valid license when agent license service returns valid', async () "
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            const result = await agentService.validateAgentLicense('agent123', 'WI', '2024

            expect(result.agentId).toBe('agent123'):
            expect(result.state).toBe('WI');
            expect(result.productCode).toBe('2024 MSIWLALB'):
            expect(result.validLicense).toBe(true);
            expect(result.orgContractNumber).toBe('TEST1234');
        });

        test('should return invalid license when agent license service returns invalid', async
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue({validLicense: false });

            const result = await agentService.validateAgentLicense('agent123', 'WI', '2016 SITERM', mockLogData);

            expect(result.agentId).toBe('agent123'):
            expect(result.validLicense).toBe(false):
        });

        test('should return cached license when cache hit with matching parameters', async ()
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            I/ First call - should fetch from service
            const result1 = await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);
            expect(result1.validLicense).toBe(true):

            1l Second call - should return from cache
            const result2 = await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);
            expect(result2.validLicense).toBe(true):

            I/ Should only call the service once due to caching
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(1):
        });

        test('should fetch from service when cache hit with different state', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            I/ First call with WI state
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            I/ Second call with different state - should fetch again
            await agentService.validateAgentLicense('agent123', 'IL', '2024 MSIWLALB', mockLogData);

            I/ Should call the service twice since state changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(2):
        });

        test('should fetch from service when cache hit with different product code', async () "
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            I/ First call
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            I/ Second call with different product code
            await agentService.validateAgentLicense('agent123', "WI', '2016 SITERM'.

            I/ Should call the service twice since product code changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(2):
        });

        test('should fetch from service when cache hit with different org contract number'.async()=>(
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            I/ Second call with different org contract number
            const differentOrglogData: LogData = f ...mockLogData, orgContractNumber: 'DIFFERENT123' };
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', differentOrglogData):

            I/ Should call the service twice since org contract changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(2):
        });

        test('should return empty AgentLicense when agentId is empty', async () => {
            const result = await agentService.validateAgentLicense('', "WI', '2024 MSIWLALB', mockLogData);

            expect(result.agentId).toBeUndefined();
            expect(result.validLicense).toBeUndefined():
            expect(agentLicenseService.getAgentLicenseFromRequest).not.toHaveBeenCalled():
        });

        test('should handle service error gracefully and cache result', async () => {
            const spylogerror = jest.spyOn(logger, 'error');
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockRejectedValue(
                new Error('Service unavailable')
            );

            const result = await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);

            expect(result.agentId).toBeUndefined();
            expect(result.validLicense).toBeUndefined():
            expect(spyLogError).toHaveBeenCalled();
        });

        test('should not reconfigure license service on subsequent calls', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            Il Clear cache and reset mocks to track new calls
            agentService.clearCache();
            jest.clearAllMocks();

            I/ Make multiple calls with different agents
            await agentService.validateAgentLicense('agent1', "WI', '2024 MSIWLALB'.mockLogData);
            await agentService.validateAgentLicense('agent2', 'IL', '2016 SITERM', mockLogData);
            await agentService.validateAgentLicense('agent3', 'MN', '2020 MSIWLALB'.mockLogData);

            I/ configure should be called at most once per test run (singleton behavior)
            I/ Since it's already configured from previous tests, it won't be called again
            expect(agentLicenseService.configure).toHaveBeenCalledTimes(0);
        });

        test('should use MEMLF company code for 2024 MSIWLALB product', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledWith(
                expect.objectContaining({
                    companyCode: 'MEMLF',
                }),
                mockLogData.correlationId
            );
        });

        test('should use CMFG company code for other products', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            await agentService.validateAgentLicense('agent123', 'WI', '2016 SITERM'.

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledWith(
                expect.objectContaining({
                    companyCode: 'CMFG',
                }),
                mockLogData.correlationId
            );
        });

        test('should set correct request properties when calling license service', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledWith(
                {
                    agentId: 'agent123',
                    stateProvinceCode: 'WI'.
                    productLineName: 'Life',
                    companyCode: 'MEMLF',
                    requestingSystem: 'FICUS InsuranceApp',
                    asofDate: moment().format('Y-MM-DD'),
                },
                `test-correlation-id'
            );
        });

        test('should log debug message when verifying license', async () => {
            const spyLogDebug = jest.spyOn(logger, 'debug');
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            expect(spyLogDebug).toHaveBeenCalledWith('Verifying Agent License', expect.any(Object);
        });

        test('should log info when license retrieved from source', async () => {
            const spyLogInfo = jest.spyOn(logger, 'info');
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            expect(spyLogInfo).toHaveBeenCalledWith(
                'Agent License validation retrieved from source',
                expect.objectContaining({
                    agentId: 'agent123',
                    state: 'WI',
                    productCode: '2024 MSIWLALB',
                    validLicense: true,
                })
            );
        });

        test('should log info when license found in cache', async () => {
            const spyLogInfo = jest.spyOn(logger, 'info');
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            I/ First call to populate cache
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            jest.clearAllMocks();

            I/ Second call should use cache
            await agentService.validateAgentLicense('agent123', "WI', '2024 MSIWLALB', mockLogData);

            expect(spyLogInfo).toHaveBeenCalledWith('Agent License found in cache', expect.any(Object);
        });

        describe('mock agent ID behavior', () => {
            const mockAgentId = 'o0000000';

            afterEach(() => {
                delete process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS;
            }];

            test('should bypass license validation for mock agent ID when mock bypass is
                process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';

                const result = await agentService.validateAgentLicense(mockAgentId, 'WI', '2024MSIWLALB', mockLogData);

                expect(result.agentId).toBe(mockAgentId);
                expect(result.state).toBe('WI');
                expect(result.productCode).toBe('2024 MSIWLALB'):
                expect(result.orgContractNumber).toBe('TEST1234'):
                expect(result.validLicense).toBe(true);
                expect(agentLicenseService.getAgentLicenseFromRequest).not.toHaveBeenCalled():
            }];

            test('should log warn when mock agent ID is detected and bypass is enabled', async (">
                const spyLogWarn = jest.spyOn(logger, `warn');
                process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';

                await agentService.validateAgentLicense(mockAgentId, "WI', '2024 MSIWLALB', mockLogData);

                expect(spyLogWarn).toHaveBeenCalledWith(
                    'Mock agent ID detected, skipping license validation',
                    expect.objectContaining({ agentId: mockAgentId, state: 'WI', productCode: '2024 MSIWLALB' })
                );
            }];

            test('should NOT bypass license validation for mock agent ID when mock bypass is disabled', async ()=> {
                (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(
                    mockAgentLicenseResponse
                );
                jest.spyOn(keyVaultService, 'getAgentServiceAccountApikey').mockResolvedValue('test-sa-key'):
                jest.spyOn(keyVaultService, 'getLicensingApikey').mockResolvedValue('test-licensing-key'):

                await agentService.validateAgentLicense(mockAgentId, "WI', '2024 MSIWLALB', mockLogData);

                expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(1);
            }];

            test('should NOT bypass license validation for non-mock agent ID even when bypass is enabled', async () => {
                process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';
                (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(
                    mockAgentLicenseResponse
                );
                jest.spyOn(keyVaultService, 'getAgentServiceAccountApikey').mockResolvedValue('test-sa-key'):
                jest.spyOn(keyVaultService, 'getLicensingApikey').mockResolvedValue('test-licensing-key');

                await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);

                expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeencCalledTimes(1);
            }];
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 98. `InsuranceApp/src/services/_tests_/InsuranceAppService-RiderFrequency.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService-RiderFrequency.test.ts" type=".ts" size="15668" lines="471" chars="15668" startLine="14680" endLine="15154" -->
```ts
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('validateRiderFields - isFrequencyEqual integration', () => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('successful rider validation with matching Monthly frequency', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [
                                { frequency: 'Monthly', amount: 3.5 },
                                { frequency: 'Quarterly', amount: 10.5 },
                            ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
        expect(map.get(dfi.RiderSelected(0))?.value).toBe('true');
    });

    test('successful rider validation with "month" vs "Monthly" frequency equivalence', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Month', amount: 4.25 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.25');
    });

    test('successful rider validation with "Quarterly" vs "Quarter" frequency equivalence', () "v
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Quarterly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Quarter', amount: 12.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$12.00');
    });

    test('successful rider validation with "Semiannual" vs "Semi-Annually" frequency equivalence', ()=> {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Semiannual',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Semi-Annually', amount: 22.5 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$22.50');
    });

    test('successful rider validation with "Annual" vs "Annually" frequency equivalence', () =>{
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Annual',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Annually', amount: 42.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$42.00');
    });

    test('defaults to Monthly when billingFrequency not provided', () => {
        const reqBody = {
            coverage: 15000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium:[
                                { frequency: 'Monthly', amount: 3.5 },
                                { frequency: 'Annually', amount: 42.0 },
                            ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    test('uses chosenPremium.frequency when billingFrequency not provided', () => {
        const reqBody = {
            coverage: 15000,
            chosenPremium: { frequency: 'Quarterly' },
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium:[
                                { frequency: 'Monthly', amount: 3.5 },
                                { frequency: 'Quarterly', amount: 10.5 },
                            ],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$10.50');
    });

    test('rider premium shows ?.?? when no frequency matches', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Quarterly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Annually', amount: 42.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('?.??');
    });

    test('successful validation with multiple riders at different frequencies', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15000,
                },
                {
                    name: 'Waiver of Premium',
                    productCode: 'ISRDWOP24',
                    coverage: 10000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                            premium: [{ frequency: 'Month', amount: 3.5 }],
                        },
                    ],
                },
                {
                    riderCode:'ISRDWOP24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium: [{ frequency: 'Monthly', amount: 2.0 }],
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            quote,
            app,
            map,
            >>>
        );

        expect(validateRes).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
        expect(map.get(dfi.RiderName(0)?.value).toBe('Accidental Death Benefit');
        expect(map.get(dfi.RiderProductCode(0))?.value).toBe('ISRDADB24');
        expect(map.get(dfi.RiderCoverage(0))?.value).toBe('15000');
        expect(map.get(dfi.RiderSelected(0))?.value).toBe('true');
        expect(map.get(dfi.RiderPremium(1))?.value).toBe('$2.00');
        expect(map.get(dfi.RiderName(1)?.value).toBe('Waiver of Premium');
        expect(map.get(dfi.RiderProductCode(1))?.value).toBe('ISRDWOP24');
        expect(map.get(dfi.RiderCoverage(1))?.value).toBe('10000');
        expect(map.get(dfi.Riderselected(1)?.value).toBe('true');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 99. `InsuranceApp/src/services/_tests_/InsuranceAppService-ValidateRiderFields-CEQv2.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService-ValidateRiderFields-CEQv2.test.ts" type=".ts" size="14683" lines="401" chars="14683" startLine="15160" endLine="15564" -->
```ts
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { insuranceAppUtils } from '../../utils/InsuranceAppUtils.js';
import { RIDER_PRODUCT_CODE_ADB } from '../../utils/Constants.js';

describe('validateRiderFields - CEQ v2 format support', () => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
        jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Standard');
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    // Change 1: rider matched by `name' when 'riderCode' is absent (CEQ v2)
    test('matches rider by name when riderCode is not present', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB, I/ CEQ v2 - no riderCode
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    coverageOptions: [{ coverage: 15000, premium: [{ frequency: 'Monthly', amount: 3.5 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    // Change 2: coverage resolved from tieredCoverageOptions by underwritingClassDescription
    test('resolves coverage from tieredCoverageOptions matched by underwritingclassDescription', () =>{
        jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Standard');
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 }],
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageOptions: [
                        {
                            underwritingClassDescription: 'Standard',
                            coverageOptions: [
                                { coverage: 15000, coveragePremiums: [{ frequency: 'Monthly', amount: 3.5 }1 },
                            ],
                        },
                    ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    // Change 2: alternate field name underwritingDescription
    test('resolves coverage from tieredCoverageOptions matched by underwritingDescription', () "
        jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Preferred');
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 1],
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageOptions: [
                        {
                            underwritingDescription: 'Preferred', // alternate field
                            coverageOptions: [
                                { coverage: 15000, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 }1 },
                            ],
                        },
                    ],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 2: falls back to flat coverageOptions when tieredCoverageOptions absent
    test('falls back to coverageOptions when tieredCoverageOptions is absent', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 1],
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    // no tieredCoverageOptions
                    coverageOptions: [{ coverage: 15000, premium: [{ frequency: 'Monthly', amount: 3.5 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50');
    });

    Il Change 2: falls back to flat coverageOptions when no tier matches the underwriting class
    test('falls back to coverageoptions when no tieredcoverageoptions tier matches underwritingclass', ()=>
        jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('NonStandard');
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 }1,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 100000,
                    tieredCoverageOptions: [
                        {
                            underwritingClassDescription: 'Standard',
                            coverageOptions: [
                                { coverage: 15000, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 }1 },
                            ],
                        },
                    ],
                    coverageOptions: [{ coverage: 15000, premium: [{ frequency: 'Monthly', amount: 3.5 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$3.50'); // coverageoptions fallback
    });

    // Change 2: coveragePremiums array format (CEQ v2)
    test('reads premium from coveragePremiums array', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 }],
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [{ coverage: 15000, coveragePremiums: [{ frequency: 'Monthly', amount: 4.5 }] }],
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 2: premium property inside coveragePremiums objects (CEQ v2)
    test('reads premium value from premium property inside coveragePremiums entries', () => {
        const reqBody = {
            coverage: 15000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 15000 }1,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [{ coverage: 15000, coveragePremiums: [{ frequency: 'Monthly', premium: 4.5 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$4.50');
    });

    // Change 3: ADB coverage below base Whole Life coverage is rejected
    test('rejects ISRDADB24 coverage when below base Whole Life coverage amount', () => {
        const reqBody = {
            coverage: 20000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 18000 11,
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [{ coverage: 18000, premium: [{ frequency: 'Monthly', amount: 3.5 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeDefined();
        expect(res.status).toHaveBeenCalledWith(400);
    });

    // Change 3: ADB coverage below $15,000 minimum is rejected
    test('rejects ISRDADB24 coverage when below minimum $15,000', () => {
        const reqBody = {
            coverage: 30000,
            billingFrequency: 'Monthly',
            riders: [{ name: 'Accidental Death Benefit', productCode: RIDER_PRODUCT_CODE_ADB.coverage: 10000 1],
        };
        const quote = {
            riders:[
                {
                    name: RIDER_PRODUCT_CODE_ADB,
                    isEligible: true,
                    minimumCoverageAmount: 1000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [f coverage: 10000, premium: [{ frequency: 'Monthly', amount: 4.0 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeDefined();
        expect(res.status).toHaveBeenCalledWith(400);
    });

    // Change 3: ADB rule does not affect other rider product codes
    test('does not apply ADB coverage rule to non-ISRDADB24 riders', () => {
        const reqBody = {
            coverage: 30000,
            billingFrequency: 'Monthly',
            riders: [{↑ name: 'Critical Illness', productCode: 'ISRDCI24', coverage: 10000 }],
        };
        const quote = {
            riders:[
                {
                    name:'ISRDCI24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [{ coverage: 10000, premium: [{ frequency: 'Monthly', amount: 5.0 }1 }1,
                },
            ],
        };
        const map = new Map<string, InsuranceAppDataValue>();
        const res = mockResponse();

        const result = insuranceAppService.validateRiderFields(
            'op'.
            'cid',
            reqBody,
            quote,
            new InsuranceApplication(),
            map,
            >>>
        );

        expect(result).toBeUndefined();
        expect(map.get(dfi.RiderPremium(0))?.value).toBe('$5.00');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 100. `InsuranceApp/src/services/_tests_/InsuranceAppService-ValidateTobacco.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService-ValidateTobacco.test.ts" type=".ts" size="14451" lines="369" chars="14451" startLine="15570" endLine="15942" -->
```ts
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';

describe('mapCommonRequestFieldsToApp', () => {
    beforeEach(() => {
        jest.resetAllMocks();
    });

    test('mapCommonRequestFieldsToApp - TAWL - maps tobaccoUse as boolean to string', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('true');
    });

    test('mapCommonRequestFieldsToApp - TAWL - maps tobaccoUse as string to string', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - TAWL - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: undefined,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAWL - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAWL - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAWL - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - TAWL - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: 'true',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Preferred Tobacco');
    });

    // Test for NON-TAWL (any product can be used that has only Standard and Preferred underwriting)

    test('mapCommonRequestFieldsToApp - SITERM B1 - maps tobaccoUse as boolean to string', () "
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('true');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - maps tobaccoUse as string to string', () =>{
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: undefined,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1L - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B1 - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2016 SITERM80',
            tobaccoUse: 'true',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - maps tobaccoUse as boolean to string', () "
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('true');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - maps tobaccoUse as string to string', () =>{
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const tobaccoUse = map.get(dfi.TobaccoUse)?.value;
        expect(tobaccoUse).toBe('false');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is undefined', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: undefined,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is true', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is false', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: false,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is string "false"', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: 'false',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Non-Tobacco');
    });

    test('mapCommonRequestFieldsToApp - SITERM B2 - when tobaccoUse is "true"', () => {
        const reqBody = {
            productCode: '2017 SITERM80 B2',
            tobaccoUse: 'true',
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const underwritingClass = map.get(dfi.StartAppUnderwritingClass)?.value;
        expect(underwritingClass).toBe('Standard Tobacco');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 101. `InsuranceApp/src/services/_tests_/InsuranceAppService-Validations.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService-Validations.test.ts" type=".ts" size="26723" lines="704" chars="26723" startLine="15948" endLine="16655" -->
```ts
   ort type { MicroserviceResponse } from 'cmfg-dlx-common';
   ort { iogger. responseBuilder } from 'cmfg-dlx-common':
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';

describe('Insurance App Service Test Cases for Field Validations', () => {
    beforeEach(() => {
        jest.resetAllMocks();
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('isValidSSN - valid with dashes', async () => {
        const isValid = insuranceAppService.isValidSSN('123-12-1234');
        expect(isValid).toBeUndefined();
    });

    test('isValidSSN - valid without dashes', async () => {
        const isValid = insuranceAppService.isValidSSN('123121234');
        expect(isValid).toBeUndefined();
    });

    test('isValidSSN - undefined ssn', async () => {
        const isValid = insuranceAppService.isValidSSN(undefined);
        expect(isValid).toContain('Missing');
    });

    test('isValidSSN - ssn only whitespace', async () => {
        const isValid = insuranceAppService.isValidSSN(' ');
        expect(isValid).toContain('empty");
    });

    test('isValidSSN - ssn not 9 digits', async () => {
        const isValid = insuranceAppService.isValidSSN('1231231234');
        expect(isValid).toContain('not 9 digits');
    });

    test('isValidSSN - ssn not 9 digits with dashes', async () => {
        const isValid = insuranceAppService.isValidSSN('123-45-12');
        expect(isValid).toContain('not 9 digits');
    });

    test('isValidSSN - ssn starts with a 9', async () => {
        const isValid = insuranceAppService.isValidSSN('923-45-1212');
        expect(isValid).toContain('starts with a 9');
    });

    test('isValidSSN - ssn 123456789', async () => {
        const isValid = insuranceAppService.isValidSSN('123456789');
        expect(isValid).toContain('sequential digits 1-9');
    });

    test('isValidSSN - 5sn 123-45-6789', async () => {
        const isValid = insuranceAppService.isValidSSN('123-45-6789');
        expect(isValid).toContain('sequential digits 1-9');
    });

    test('isValidSSN - ssn Area segment 666', async () => {
        const isValid = insuranceAppService.isValidSSN('666-45-6789');
        expect(isValid).toContain('Area segment 666');
    });

    test('isValidSSN - ssn Area segment 000', async () => {
        const isValid = insuranceAppService.isValidSSN('000-45-6789');
        expect(isValid).toContain('Area segment 000');
    });

    test('isValidSSN - ssn Group segment 00', async () => {
        const isValid = insuranceAppService.isValidSSN('123-00-6789');
        expect(isValid).toContain('Group segment O0');
    });

    test('isValidSSN - ssn Serial segment 0000', async () => {
        const isValid = insuranceAppService.isValidSSN('123-12-0000');
        expect(isValid).toContain('Serial segment 0000');
    });

    test('isValidSSN - ssn single repeating digit', async () => {
        const isValid = insuranceAppService.isValidSSN('222-22-2222');
        expect(isValid).toContain('single repeating digit');
    });

    test('isValidAddressFirstLine - valid', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('123 Main St.');
        expect(isValid).toBeUndefined();
    });

    test('isValidAddressFirstLine - undefined address line', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine(undefined);
        expect(isValid).toContain('Missing');
    });

    test('isValidAddressFirstLine - address line has only whitespace', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine(' ');
        expect(isValid).toContain('empty");
    });

    test('isValidAddressFirstLine - address line has no alpha', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('123');
        expect(isValid).toContain('1 alphabetic character');
    });

    test('isValidAddressFirstLine - address line has no numeric', async () => {
        const isValid = insuranceAppService.isValidAddressFirstLine('Main St.');
        expect(isValid).toContain('1 numeric character');
    });

    test('isAllowedAddressCharacters - valid', async () => {
        const isValid = insuranceAppService.isAllowedAddressCharacters('123 Main St.');
        expect(isValid).toBeUndefined();
    });

    test('isAllowedAddressCharacters - disallowed character', async () => {
        const isValid = insuranceAppService.isAllowedAddressCharacters('123* Main St.');
        expect(isValid).toContain('contains invalid characters');
    });

    test('isAllowedAccountCharacters - valid', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('A100-223-43');
        expect(isValid).toBeUndefined();
    });

    test('isAllowedAccountCharacters - disallowed character', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('1000.0002.34');
        expect(isValid).toContain('may only contain');
    });

    test('isAllowedAccountCharacters - must be 4-17 char', async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('A1-2');
        expect(isValid).toContain('must be 4-17 characters');
    });

    test("isAllowedAccountCharacters - cannot be all O's", async () => {
        const isValid = insuranceAppService.isAllowedAccountCharacters('000000-00');
        expect(isValid).toContain("cannot be all 0's");
    });

    test('isValidPhoneNumber - valid', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('5558675309');
        expect(isValid).toBeUndefined();
    });

    test('isValidPhoneNumber - disallowed character', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('555+867]5309');
        expect(isValid).toContain('contains invalid characters');
    });

    test('isValidPhoneNumber - all the same digits', async () => {
        const isValid = insuranceAppService.isValidPhoneNumber('55555555');
        expect(isValid).toContain('all the same digits');
    });

    test('validateAppFields - success', async () => {
        const reqBody = {};
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(validateRes).toBeUndefined();
    });

    test('validateAppFields - invalid SSN', async () => {
        const reqBody = {
            applicant: {
                socialSecurityNumber: '000-00-0000',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid applicant Address Line 1', async () => {
        const reqBody = {
            applicant: {
                address1: 'Main St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant Address Line 1', async () => {
        const reqBody = {
            applicant: {
                address1: '12 Main & Second St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant Address Line 2', async () => {
        const reqBody = {
            applicant: {
                address1: '123 Main St.',
                address2: 'Harvard & South',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in applicant phone', async () => {
        const reqBody = {
            applicant: {
                address1: '123 Main St.',
                phoneNumber: '555|867|5309°,
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid secondary addressee Address Line 1', async () => {
        const reqBody = {
            secondaryAddressee: {
                address1: '1234',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in secondary addressee Address Line 1', async () =>{
        const reqBody = {
            secondaryAddressee: {
                address1: '123 & 4th St.',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in secondary addressee Address Line 2', async () =>{
        const reqBody = {
            secondaryAddressee: {
                address1: '123 4th St.',
                address2: "William & Mary',
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateAppFields - invalid chars in secondary addressee phone number', async () => {
        const reqBody = {
            secondaryAddressee: {
                address1: '123 4th St.',
                phoneNumber: '5551867|5309°,
            },
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateAppFields('operation', 'correlationId', reqBody, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty riders collection', async () => {
        const reqBody = {
            riders: [],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const validateRes = insuranceAppService.validateRiderFields(
            'operation',
            'correlationId',
            reqBody,
            {},
            app,
            map,
            >>>
        );
        expect(validateRes).toBeUndefined();
    });

    test('validateRiderFields - missing rider productCode', async () => {
        const reqBody = {
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty rider productCode', async () => {
        const reqBody = {
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: *',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - missing rider name', async () => {
        const reqBody = {
            riders:[
                {
                    productCode: 'ISRDADB24',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app,
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - empty rider name', async () => {
        const reqBody = {
            riders:[
                {
                    name:·',
                    productCode: 'ISRDADB24',
                    coverage: 1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - missing coverage', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - coverage too large', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 10000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map,res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - negative coverage amount', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: -1000,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - non-integer coverage amount', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 1000.5,
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - invalid coverage amount', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 'None',
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppSserVice.validateRiderFieldS('operation', 'correlationId', reqBOdy, {, app, map, res);
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount too low', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 2000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyOn(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Rider "coverage" amount below minimum'),
            expect.anything()
        );
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount too high', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 400000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyOn(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Rider "coverage" amount above maximum'),
            expect.anything()
        );
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider coverage amount not in quote', async () => {
        const reqBody = {
            coverage: 15000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 15500,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: true,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 15000,
                        },
                        {
                            coverage: 16000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyOn(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Rider "coverage" amount not in quote'),
            expect.anything()
        );
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider ineligible', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Accidental Death Benefit',
                    productCode: 'ISRDADB24',
                    coverage: 5000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode:'ISRDADB24',
                    isEligible: false,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyOn(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledWith(expect.stringContaining('Ineligible for rider'), expect.anything());
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('validateRiderFields - rider not found in quote', async () => {
        const reqBody = {
            coverage: 5000,
            riders:[
                {
                    name: 'Extra',
                    productCode: 'EXTRA',
                    coverage: 5000,
                },
            ],
        };
        const quote = {
            riders:[
                {
                    riderCode: 'ISRDADB24',
                    isEligible: false,
                    minimumCoverageAmount: 5000,
                    maximumCoverageAmount: 10000,
                    coverageOptions: [
                        {
                            coverage: 5000,
                        },
                    ],
                },
            ],
        };
        const app = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();
        const spyInfologger = jest.spyOn(logger, 'info');
        jest.spyOn(responseBuilder, 'BadRequest');

        insuranceAppService.validateRiderFields('operation', 'correlationId', reqBody, quote, app, map, res);
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Invalid rider "productCode"'),
            expect.anything()
        );
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 102. `InsuranceApp/src/services/_tests_/InsuranceAppService-ValidEmail.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService-ValidEmail.test.ts" type=".ts" size="4925" lines="125" chars="4925" startLine="16661" endLine="16789" -->
```ts
import { insuranceAppService } from '../InsuranceAppService.js';

describe('Insurance App Service Test Cases for Email', () => ({
    beforeEach(() => {
        jest.resetAllMocks();
    });

    test('isValidEmail - valid', async () => ({
        const isValid = insuranceAppService.isValidEmail('test@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - valid, hyphens allowed', async () => {
        const isValid = insuranceAppService.isValidEmail('test-mail@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - valid, periods allowed', async () => {
        const isValid = insuranceAppService.isValidEmail('test.mail@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - emails with comments in () not validated', async () => {
        const isValid = insuranceAppService.isValidEmail('test(test#1)@gmail');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - emails with quoted strings not validated', async () => {
        const isValid = insuranceAppService.isValidEmail('test"test#1"@gmail');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - undefined', async () => {
        const email = undefined;
        const isValid = insuranceAppService.isValidEmail(email);
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - null', async () => {
        const email: string | null = null;
        const isValid = insuranceAppService.isValidEmail(email);
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - empty', async (() =>{
        const isValid = insuranceAppService.isValidEmail('");
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email does not have an @', async () => {
        const isValid = insuranceAppService.isValidEmail('test.gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email does not have a period', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email contains consecutive periods', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail..com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email contains multiple @ chars', async () => {
        const isValid = insuranceAppService.isValidEmail('test@mail@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email has empty parts (such as "test@.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('test@.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email has empty parts (such as "@gmail.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email has empty parts (such as "test@gmail")', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - local part starts with a period (such as ".test@gmail.com")"', async () => {
        const isValid = insuranceAppService.isValidEmail('.test@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - local part ends with period (such as "test.@gmail.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('test.@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - domain part starts with period or hyphen (such as "test@.gmail.com")', async()=>
        const isValid = insuranceAppService.isValidEmail('test@.gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - domain part starts with period or hyphen (such as "test@-gmail.com")', async()=>
        const isValid = insuranceAppService.isValidEmail('test@-gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - domain part ends with period or hyphen (such as "test@gmail.com.")'.async ()=>「
        const isValid = insuranceAppService.isValidEmail('test@gmail.com.');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - domain part ends with period or hyphen (such as "test@gmail.com-")'.async ()=>「
        const isValid = insuranceAppService.isValidEmail('test@gmail.com-');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - invalid characters in local part (such as "te[st@gmail.com")', async
        const isValid = insuranceAppService.isValidEmail('te[st@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - invalid characters in domain part (such as "test@gmaail.com")', async
        const isValid = insuranceAppService.isValidEmail('test@gmail.com');
        expect(isValid).toBeFalsy();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 103. `InsuranceApp/src/services/_tests_/InsuranceAppService.test.ts`
   - CODESCAN FILE START path="InsuranceApp/src/services/ tests /InsuranceAppService.test.ts"
<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/InsuranceAppService.test.ts" type=".ts" size="54199" lines="1358" chars="54199" startLine="16795" endLine="18156" -->
```ts
import dotenv from 'dotenv';
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { insuranceAppService } from '../InsuranceAppService.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { dlxEncryptionApiClient } from '../../utils/DlxEncryptionApiClient.js';
import { ipaApiClient } from '../../utils/InsuranceProviderAdapterApiClient.js';
import { dlxUSPSApiClient } from '../../utils/DlxUSPSApiClient.js';
import { insuranceAppUtils } from '../../utils/InsuranceAppUtils.js';
import type { RequestContext } from '../../utils/RequestContext.js';

describe('Insurance App Service Test Cases', () => {
    // setup the ENV config
    dotenv.config({ quiet: true 1);

    beforeEach(() => {
        jest.resetAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('Map Common Request Fields', async () => {
        const reqBody = {
            productCode: '2024 MSIWLALB',
            tobaccoUse: true,
            billingMethod: 'CreditCard',
            billingFrequency: 'Quarterly',
        };
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const pType = map.get(dfi.LifeInsuranceProductType)?.value;
        expect(pType).toBe('Term Life');
    });

    test('Map Common Request Fields - empty request', async () => {
        const reqBody = {};
        const coreProduct = {
            type: 'Life',
            subtype: 'Term',
        };
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.mapCommonRequestFieldsToApp(reqBody, map, coreProduct);
        const pType = map.get(dfi.LifeInsuranceProductType)?.value;
        expect(pType).toBe('Term Life');
        const billMethod = map.get(dfi.BillingMethod)?.value;
        expect(billMethod).toBe('ACH');
        const billFreq = map.get(dfi.BillingFrequency)?.value;
        expect(billFreq).toBe('Monthly');
    });

    test('verifyRequiredAppFields - minimal', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM");

        const age = map.get(dfi.ApplicantAge)?.value;
        expect(age).toBeDefined();
    });

    test('verifyRequiredAppFields - alternate DOB format mm/dd/y', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '01/15/1980',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM");

        const age = map.get(dfi.ApplicantAge)?.value;
        expect(age).toBeDefined();
    });

    test('verifyRequiredAppFields - DOB fields', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM');

        const dob = map.get(dfi.DateOfBirth)?.value;
        expect(dob).toBe('1980-01-15');

        const dobDisplay = map.get(dfi.DateOfBirthFormatted)?.value;
        expect(dobDisplay).toBe('01/15/1980');
    });

    test('verifyRequiredAppFields - Gender - Male', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'm',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM");

        const genderField = map.get(dfi.Gender)?.value;
        expect(genderField).toBe('Male');
    });

    test('verifyRequiredAppFields - Gender - Female', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'f',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeUndefined();

        const pCode = map.get(dfi.LifeInsuranceProductCode)?.value;
        expect(pCode).toBe('2016 SITERM');
        expect(iApp.productCode).toBe('2016 SITERM");

        const genderField = map.get(dfi.Gender)?.value;
        expect(genderField).toBe("Female');
    });

    test('verifyRequiredappFields - fail, no product', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            // productCode: "2016 SITERM",
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing or invalid productCode').
            expect.anything()
        );
    });

    test('verifyRequiredAppFields - fail, invalid CU contract number', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-01',
            },
            creditUnion: {
                contractNumber: '1234',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('invalid contract number'),
            expect.anything()
        );
    });

    test('verifyRequiredAppFields - fail, no state or zip code', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                // state: "WI",
                gender: 'Male',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing state abbreviation or zip code'),
            expect.anything()
        );
    });

    test('verifyRequiredAppFields - fail, invalid state abbr', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WIS',
                gender: 'Male',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('invalid state abbreviation').
            expect.anything()
        );
    });

    test('verifyRequiredAppFields - fail, invalid zip code', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                postalCode: '1234',
                gender: 'Male',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeDefined();

        expect(spywarnLogger).toHaveBeenCalledwith(expect.stringcontaining('invalid postal code'), expect.anything());
    });

    test('verifyRequiredAppFields - fail, no value for gender', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: '",
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('missing sex at birth'), expect.anything());
    });

    test('verifyRequiredAppFields - fail, invalid gender', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'None',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('unsupported sex at birth').
            expect.anything()
        );
    });

    test('verifyRequiredAppFields - fail, no DOB', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                // date0fBirth: "2100-01-01"
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map,res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('missing date of birth'), expect.anything());
    });
    test('verifyRequiredAppFields - fail, invalid DOB', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '2100-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('invalid date of birth'), expect.anything());
    });

    test('verifyRequiredAppFields - fail, missing coverage', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const reqBody = {
            productCode: '2016 SITERM',
            // coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Female',
                date0fBirth: '1980-01-01',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        const res: MicroserviceResponse = mockResponse();

        const resp = insuranceAppService.verifyRequiredAppFields('test', '1234', reqBody, iApp.map, res);

        expect(resp).toBeDefined();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('missing or invalid coverage'),
            expect.anything()
        );
    });

    test('mapCASV1RequestFieldsToApp - minimal', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(dlxEncryptionApiClient, 'encryptSSN').mockResolvedValueOnce('1234');

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - w/ SSN', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
                socialSecurityNumber: '123456789',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(dlxEncryptionApiClient, 'encryptSSN').mockResolvedValueOnce('1234');

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const eSSN = map.get(dfi.ApplicantSSN)?.value;
        expect(eSSN).toBeDefined();
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq O', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: 'O',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('None');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 1', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '1',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 3', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '3',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Quarterly');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 6', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '6',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Semiannual');
    });

    test('mapCASV1RequestFieldsToApp - numeric billing freq 12', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '12',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Annual');
    });

    test('mapCASV1RequestFieldsToApp - beneficiaries', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            beneficiaries: [
                {
                    relationship: 'Child',
                    firstName: 'Susan',
                    lastName: 'Smith',
                },
                {
                    relationship: 'Friend',
                    firstName: 'Robert',
                    middleName: 'Thomas',
                    lastName: 'Martin',
                    suffix: 'SR',
                },
            ],
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - Partner Contract Number', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaapiClient, 'getOrgInfo').mockResolvedValue({
            marketingName: 'Marketing Name',
            operationalName: 'Operational Name',
            legalName: 'Legal Name',
        });

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Marketing Name');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            billingFrequency: '9',
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaapiClient, 'getOrgInfo').mockResolvedValue({
            operationalName: 'Operational Name',
            legalName: 'Legal Name',
        });

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Operational Name');
        const bFreq = map.get(dfi.BillingFrequency)?.value;
        expect(bFreq).toBe('Monthly');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number, only Legal Name', async () => {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaapiClient, 'getOrgInfo').mockResolvedValueOnce({
            legalName: 'Legal Name',
        });

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number and Partner not swapped for Branding', async ()=> {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '12345678',
            },
            creditUnion: {
                contractNumber: '87654321',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            legalName: 'Legal Name',
        });

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });

    test('mapCASV1RequestFieldsToApp - CU Contract Number and Partner are swapped for Branding', async ()=> {
        const reqBody = {
            productCode: '2016 SITERM',
            coverage: 10000,
            applicant: {
                state: "WI',
                gender: 'Male',
                date0fBirth: '1980-01-15',
            },
            partner: {
                contractNumber: '04814564',
            },
            creditUnion: {
                contractNumber: '12345678',
            },
        };
        const iApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();

        jest.spyOn(ipaApiClient, 'getOrgInfo').mockResolvedValue({
            legalName: 'Legal Name',
        });

        const resp = await insuranceAppService.mapCASV1RequestFieldsToApp('test', reqBody, iApp, map, ());

        expect(resp).toBeUndefined();
        const pName = map.get(dfi.CoBrandingMarketingName)?.value;
        expect(pName).toBe('Legal Name');
    });
    test('fetchLocationFromZip - ok', async () => {
        jest.spyOn(dlxUSPSApiClient, 'getCityStates').mockResolvedValueOnce([]);
        const cityStates = await insuranceAppService.fetchLocationFromZip('test', '1234', "51730');
        expect(cityStates).toBeDefined();
    });

    test('fetchLocationFromZip - fail', async () => {
        jest.spyOn(dlxUSPSApiClient, 'getCityStates').mockImplementationOnce(() => {
            throw new Error('Request failed');
        });
        const cityStates = await insuranceAppService.fetchLocationFromZip('test', '1234', "51600');
        expect(cityStates).toBeUndefined();
    });

    test('getQuoteForApp', async () => {
        const iApp = new InsuranceApplication();
        iApp.productCode = 'a';
        const map = new Map<string, InsuranceAppDataValue>();
        map.set(dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'true'));
        map.set(dfi.LifeInsuranceProductCoverage, new InsuranceAppDatavalue(dfi.LifeInsuranceProductCoverage, '10000');
        map.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        map.set(
            dfi.StartAppPartnerContractNumber.
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '12345678')
        );
        map.set(dfi.ApplicantcurrentAddressState, new InsuranceAppDataValue(dfi.ApplicantcurrentAddressState, "WI');
        map.set(
            dfi.ApplicantCurrentAddressZipCode,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressZipCode, '12345')
        );
        map.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        map.set(dfi.QuoteDOB, new InsuranceAppDataValue(dfi.QuoteDOB, '01/01/1988'));
        map.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');

        jest.spyOn(ipaApiClient, 'generateQuote').mockResolvedValueOnce({
            quotes:[
                {
                    productCode: 'a',
                    calculatedIssueAge: 'O',
                    isEligible: 'true',
                    coverageOptions: [
                        {
                            billingMethod: 'ACH',
                            billingFrequency: 'Monthly',
                            underwritingClassCode: 'S',
                            coveragePremiums: [
                                {
                                    coverage: '10000',
                                    premium: '10.25',
                                },
                            ],
                        },
                    ],
                    riders: [],
                    billingOptions: [],
                    coverageMap: [],
                    isDollarDeviated: 'false',
                    dollarDeviatedAmount: 'O',
                    lineOfBusiness: 'Life',
                    systemProductCode: 'a',
                    perLifeMaxCoverage: '100000',
                },
            ],
        });

        const resp = await insuranceAppService.getQuoteForApp('1234', map, iApp);

        expect(resp).toBeDefined();
    });

    test('setMapValue', async () => {
        const map = new Map<string, InsuranceAppDataValue>();
        insuranceAppService.setMapValue(map, '1', undefined);
        insuranceAppService.setMapValue(map, '2', null);
        insuranceAppService.setMapValue(map, '3', '");
        insuranceAppService.setMapValue(map, '4', 'A');
        insuranceAppService.setMapValue(map, '5', true);
        insuranceAppService.setMapValue(map, '6', 'true');
        insuranceAppService.setMapValue(map, '7', 7);
        insuranceAppService.setMapValue(map, '8', '8');
        insuranceAppService.setMapValue(map, '9', [1, 2, 3] as any);
        insuranceAppService.setMapValue(map, '10', { a: 'b' } as any);

        expect(map.get('1')).toBe(undefined);
        expect(map.get('2')).toBe(undefined);
        expect(map.get('3')).toBe(undefined);
        expect(map.get('4')?.fieldCode).toBe('4");
        expect(map.get('4')?.value).toBe('A');
        expect(map.get('5')?.value).toBe('true');
        expect(map.get('6')?.value).toBe('true');
        expect(map.get('7')?.value).toBe('7");
        expect(map.get('8')?.value).toBe('8');
        expect(map.get('9')).toBe(undefined);
        expect(map.get('10')).toBe(undefined);
    });

    test('getPrimaryCoverageOptions - for Standard underwriting class', async () => {
        const coverageOption = {
            coverage: '10000',
            premium: [
                {
                    frequency: 'Monthly',
                    amount: '10.25',
                },
            ],
        };
        const quote = {
            productCode: 'a',
            coverageOptions: [coverageOption],
        };
        const spyInfologger = jest.spyOn(logger, 'info');
        const result = insuranceAppService.getPrimaryCoverageOptions(quote, 'Standard', '1234');
        expect(spyInfoLogger).not.toHaveBeenCalledWith(
            expect.stringContaining('Use Matched Underwriting Coverage Option'),
            expect.anything()
        );
        // No options matched 'Standard' (no underwritingDescription), so original options are returned
        expect(result).toEqual([coverageOption]);
    });

    test('getPrimaryCoverageOptions - for Preferred underwriting class', async () => {
        const preferredOption = {
            billingMethod: 'ACH',
            billingFrequency: 'Monthly',
            underwritingClassCode: 'N',
            underwritingDescription: 'Preferred Tobacco',
            coveragePremiums: [{ coverage: '5000', premium: 15.71 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            calculatedIssueAge: O,
            isEligible: true,
            coverageOptions: [preferredOption],
        };
        const spyInfologger = jest.spyOn(logger, 'info');
        const result = insuranceAppService.getPrimaryCoverageOptions(quote, 'Preferred Tobacco', '1234');
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Use Matched Underwriting Coverage Option'),
            expect.anything()
        );
        // Matched option is returned
        expect(result).toEqual([preferredOption]);
    });

    test('getPrimaryCoverageOptions - returns original options when no underwriting descriptionmatches', ()=>{
        // Regression: previously an empty array was returned when nothing matched
        const standardOption = {
            billingMethod: 'ACH',
            billingFrequency: 'Monthly',
            underwritingClassCode: 'S',
            underwritingDescription: 'Standard',
            coveragePremiums: [{ coverage: '10000', premium: 25.5 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            coverageOptions: [standardOption],
        };
        const result = insuranceAppService.getPrimaryCoverageOptions(quote, 'Preferred Tobacco', '1234');
        // 'Standard' does not include 'Preferred Tobacco', so original options must be preserved
        expect(result).toEqual([standardOption]);
    });

    test('getPrimaryCoverageOptions - filters to only matching options when multiple options exist', () =>{
        const preferredOption = {
            underwritingDescription: 'Preferred Tobacco',
            coveragePremiums: [{ coverage: '5000', premium: 15.71 }],
        };
        const standardOption = {
            underwritingDescription: 'Standard',
            coveragePremiums: [{ coverage: '10000', premium: 25.5 }],
        };
        const quote = {
            productCode: '2024 MSIWLALB',
            coverageOptions: [preferredOption, standardOption],
        };
        const result = insuranceAppService.getPrimaryCoverageOptions(quote, 'Preferred Tobacco', '1234');
        expect(result).toEqual([preferredOption]);
        expect(result).toHaveLength(1);
    });

    describe('setRiderPremiumsFromQuote - PaymentAmountFreq calculation', () => {
        const buildQuote = (coverageOptions: any[], riders: any[] = [1) => ({
            productCode:'a',
            coverageOptions,
            riders,
        });

        const buildCoverageOption = (
            billingFrequency: string.
            coveragePremiums: { coverage: string; premium: number }[],
            underwritingDescription = 'Standard'
        )=(
            billingMethod: 'ACH'.
            billingFrequency,
            underwritingClassCode: 'S',
            underwritingDescription,
            coveragePremiums,
        });

        const setupDataFieldsMap = (
            coverage: string,
            frequency: string.
            riderSelections: { selected: string; premium: string }[] = []

            const map = new Map<string, InsuranceAppDataValue>();
            map.set(
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, coverage)
            );
            map.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, frequency);
            riderSelections.forEach((rider, i) => {
                map.set(dfi.RiderSelected(i), new InsuranceAppDataValue(dfi.RiderSelected(i).rider.selected));
                map.set(dfi.RiderPremium(i), new InsuranceAppDataValue(dfi.RiderPremium(i).
            });
            return map;
        };

        beforeEach(() => {
            jest.spyOn(insuranceAppUtils, 'getUnderwritingClass').mockReturnValue('Standard');
        });

        test('sets PaymentAmountFreq with base premium only when no riders selected', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '10OO0', premium: 25.5 }1)]);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$25.50 Monthly');
        });

        test('sets PaymentAmountFreq with base premium + selected rider premiums', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '10OO0', premium: 25.5 }1)]);
            const map = setupDataFieldsMap('10000', 'Monthly', [
                { selected: 'true', premium: '$5.00' },
                { selected: 'true', premium: '$3.25' },
            ]];
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$33.75 Monthly');
        });

        test('excludes unselected rider premiums from total', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '10OO0', premium: 20 }1)1);
            const map = setupDataFieldsMap('10000', 'Monthly', [
                { selected: 'true', premium: '$5.00' },
                { selected: 'false', premium: '$10.00' },
            ]];
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$25.00 Monthly');
        });

        test('uses 0 base premium when coverage does not match quote', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '50OO0', premium: 100 }J)1);
            const map = setupDataFieldsMap('10000', 'Monthly', [f selected: 'true', premium: *$5.00° }1);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$5.00 Monthly');
        });

        test('uses 0 base premium when frequency does not match quote', () => {
            const quote = buildQuote([buildCoverageOption('Annual', [f coverage: '10OO0',
            const map = setupDataFieldsMap('10OO0', 'Monthly', [f selected: 'true', premium: *$7.50' }1);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$7.50 Monthly');
        });

        test('sets PaymentAmountFreq to $O.00 when no match and no riders', () => {
            const quote = buildQuote([buildCoverageOption('Annual', [f coverage: '50OO0', premium: 300 }J)1);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('SO.00 Monthly');
        });

        test("handles empty coverageOptions gracefully', () => {
            const quote = buildQuote([I);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('SO.00 Monthly');
        });

        test("handles undefined coverageOptions gracefully', () => {
            const quote = { productCode: 'a', riders: [1 };
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('SO.00 Monthly');
        });

        test('uses Quarterly frequency in PaymentAmountFreq label', () => {
            const quote = buildQuote([buildCoverageOption('Quarterly', [{ coverage: '25000', premium: 75 }1)1);
            const map = setupDataFieldsMap('25000', 'Quarterly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$75.00 Quarterly');
        });

        test('frequency matching is case-insensitive', () => {
            const quote = buildQuote([buildCoverageOption('monthly', [f coverage: '10OO0', premium: 30 }1)1);
            const map = setupDataFieldsMap('10000', 'Monthly');
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$30.00 Monthly');
        });

        test('defaults frequency to Monthly when BillingFrequency not in map', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '10OO0', premium: 15 }1)1);
            const map = new Map<string, InsuranceAppDataValue>();
            map.set(
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')
            );
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            expect(paymentAmountFreq).toBe('$15.00 Monthly');
        });

        test('sums multiple selected riders with base premium correctly', () => {
            const quote = buildQuote([buildCoverageOption('Monthly', [f coverage: '10OO0', premium: 10 }1)1);
            const riderSelections = [
                { selected: 'true', premium: '$2.00' },
                { selected: 'true', premium: '$3.00' },
                { selected: 'false', premium: '$4.00' },
                { selected: 'true', premium: '$1.50' },
            ];
            const map = setupDataFieldsMap('10000', 'Monthly', riderSelections);
            const iApp = new InsuranceApplication();

            insuranceAppService.setRiderPremiumsFromQuote(map, iApp, quote, '1234');

            const paymentAmountFreq = map.get(dfi.PaymentAmountFreq)?.value;
            // base 10 + riders 2+3+1.5 = 16.50
            expect(paymentAmountFreq).toBe('$16.50 Monthly');
        });

        test('keeps BillingAmount as base premium and uses rider premium for the underwriting class', ()=>
            const quote = buildQuote(
                [buildcoverageoption('Quarterly', [[ coverage: '1000', premium: 30 }])],
                [
                    {
                        name: 'ISRDADB24',
                        isEligible: true,
                        coverageOptions: [
                            buildCoverageOption('Quarterly', [{ coverage: '15000', premium: 9 }], 'Preferred').
                            buildCoverageOption('Quarterly', [f coverage: '15000', premium: 6}},'Standard'),
                        ],
                    },
                ]
            );
            const map = setupDataFieldsMap('10000', 'Quarterly', [f selected: 'true', premium: *$2.00' }1);
            map.set(dfi.RiderProductCode(O), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'ISRDADB24`));
            map.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), '15000'));
            // combined amount saved from the payment frequency dropdown
            map.set(dfi.BillingAmount, new InsuranceAppDatavalue(dfi.BillingAmount, '$32.00');

            insuranceAppService.setRiderPremiumsFromQuote(map, new InsuranceApplication(),

            expect(map.get(dfi.RiderPremium(0))?.value).toBe('$6.00');
            expect(map.get(dfi.BillingAmount)?.value).toBe('$30.00');
            expect(map.get(dfi.PaymentAmountFreq)?.value).toBe('$36.00 Quarterly');
        });
    });

    // ---------------------------------------------------------------
    // clearSegmentsAfterAuthSection
    // ---------------------------------------------------------------

    describe('clearSegmentsAfterAuthSection', () => {
        const corrId = 'test-corr-id';

        const mockRequestContext = (): RequestContext =>
            ({
                corrId,
                schema: 'T1234',
                tenantId: 'tenant-id',
                contractNumber: 'CONTRACT',
                jwt: 'mock-jwt',
                insuranceApp: {} as InsuranceApplication,
                originalDataFields: new Map(),
            1) as RequestContext;

        const makeSegment = (
            segmentCode: string,
            sectionNumber: number,
            segmentNumber: number,
            overrides: Partial<Insurancesegment> = ({}
        ): InsuranceSegment => {
            const seg = new InsuranceSegment();
            seg.segmentCode = segmentCode;
            seg.sectionNumber = sectionNumber;
            seg.segmentNumber = segmentNumber;
            seg.completed = true;
            seg.visited = true;
            seg.segmentJSON = JSON.stringify({ isComplete: true, visited: true });
            seg.segmentJsonObj = { isComplete: true, visited: true } as any;
            return Object.assign(seg, overrides);
        };

        const makeInsuranceApp = (): InsuranceApplication => {
            const app = new InsuranceApplication();
            app.insuranceAppId = 'app-id-1234';
            return app;
        };

        beforeEach(() => {
            jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        });

        test('returns early and logs when no auth segment is found', async () => {
            const spyInfo = jest.spyOn(logger, 'info');
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1)];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp().
                segments,
                corrId
            );

            expect(spyUpdate).not.toHaveBeenCalled();
            expect(spyInfo).toHaveBeencCalledwith(expect.stringcontaining('No auth segment found'), expect.anything());
        });

        test('returns early and logs when no segments exist after the auth segment', async () "v
            const spyInfo = jest.spyOn(logger, 'info');
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp().
                segments,
                corrId
            );

            expect(spyUpdate).not.toHaveBeenCalled();
            expect(spyInfo).toHaveBeenCalledWith(
                expect.stringContaining('No segments after auth section to clear'),
                expect.anything()
            );
        });

        test('clears segments after SEGMENT-AUTHORIZATION and calls updateInsuranceSegmentsAsync', async () => {
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment, postAuthSegment];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp().
                segments,
                corrId
            );

            expect(spyUpdate).toHaveBeenCalledWith(corrId, 'T1234', [postAuthSegment]);
            expect(postAuthSegment.completed).toBe(false);
            expect(postAuthSegment.visited).toBe(false);
            expect(postAuthSegment.segmentJsonObj?.isComplete).toBe(false);
            expect(postAuthSegment.segmentJsonObj?.visited).toBe(false);
        });

        test('clears segments after SEGMENT-VOICE-SIGNATURE and calls updateInsuranceSegmentsAsync', async () => {
            const spyUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
            const voiceSigSegment = makeSegment('SEGMENT-VOICE-SIGNATURE', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-HEALTH-QUESTIONS', 2, 2);
            const laterSectionSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [
                makeSegment('SEGMENT-PERSONAL-INFO', 1, 1),
                voiceSigSegment,
                postAuthSegment,
                laterSectionSegment,
            ];

            await insuranceAppService.clearSegmentsAfterAuthSection(
                mockRequestContext(),
                makeInsuranceApp().
                segments,
                corrId
            );

            expect(spyUpdate).toHaveBeenCalledWith(corrId, 'T1234', [postAuthSegment, laterSectionSegmentl);
            expect(postAuthSegment.completed).toBe(false);
            expect(laterSectionSegment.completed).toBe(false);
        });

        test('patches in-memory progress items for sections after the auth section', async () ">←
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [makeSegment('SEGMENT-PERSONAL-INFO', 1, 1), authSegment, postAuthSegment];

            const app = makeInsuranceApp();
            app.progress = {
                progressItemList: [
                    {
                        sectionNumber: 1,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                    {
                        sectionNumber: 2,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                    {
                        sectionNumber: 3,
                        isComplete: true,
                        progressSegmentsComplete: 1,
                        segments: [{ isComplete: true }],
                    },
                ],
            } as any:
            app.progressJSON = JSON.stringify(app.progress);

            await insuranceAppService.clearSegmentsAfterAuthSection(mockRequestContext(), app, segments, corrId);

            // Section 2 is the auth section - should NOT be cleared
            expect(app.progress?.progressItemList[1].isComplete).toBe(true);
            // Section 3 is after the auth section - should be cleared
            expect(app.progress?.progressItemList[2].isComplete).toBe(false);
            expect(app.progress?.progressItemList[2].progressSegmentsComplete).toBe(0);
            expect(app.progress?.progressItemList[2].segments[0].isComplete).toBe(false);
        });

        test('catches and swallows repo errors without rethrowing', async () => {
            jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockRejectedValueOnce(
                new Error('DB failure')
            );
            const spyException = jest.spyOn(logger, 'exception');
            const authSegment = makeSegment('SEGMENT-AUTHORIZATION', 2, 1);
            const postAuthSegment = makeSegment('SEGMENT-REVIEW-AND-SUBMIT', 3, 1);
            const segments = [authSegment, postAuthSegment];

            await expect(
                insuranceAppService.clearSegmentsAfterAuthSection(
                    mockRequestContext(),
                    makeInsuranceApp(),
                    segments,
                    corrId
                )
            ).resolves.toBeUndefined():

            expect(spyException).toHaveBeenCalledWith(
                expect.stringContaining('Failed to clear segments after auth section'),
                expect.any(Error),
                expect.anything()
            );
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 104. `InsuranceApp/src/services/_tests_/KeyVaultService.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/KeyVaultService.test.ts" type=".ts" size="2785" lines="76" chars="2785" startLine="18162" endLine="18241" -->
```ts
import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import type { getSecretValue as GetSecretValue } from 'cmfg-dlx-common';

const common = await import('cmfg-dlx-common');
const mockGetSecretValue = jest.fn() as jest.MockedFunction<typeof GetSecretValue>;

jest.unstable_mockModule('cmfg-dlx-common', () =>(f
    ...common,
    getSecretValue: mockGetSecretValue,
}));

const { dataCache, logger } = common;
const { default: keyVaultService } = await import('../KeyVaultService.js');

describe('Key Vault Service Test Cases', () => {
    // setup the ENV config
    dotenv.config({ quiet: true 1);

    const getSecretValueSpy = mockGetSecretValue;
    beforeEach(() => {
        jest.resetAllMocks();
        dataCache.flushAll();
    });

    test('getPaymentsAPIKey throws error on the first run', async () => {
        const spyLogerror = jest.spyOn(logger, 'error');
        getSecretValueSpy.mockImplementation(() => {
            throw new Error('Test Error');
        });
        const keyVal = await keyVaultService.getPaymentsAPIKey();
        expect(spyLogError).toHaveBeenCalled();
        expect(keyVal).toBe('");
    });

    test('getPaymentsAPIKey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getPaymentsAPIKey();
        expect(keyVal).toBe('123456789');
        expect(getsecretValuespy).toHaveBeencCalledwith('Payments-APIKey');
    });

    test('getAgentServiceAccountApikey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getAgentServiceAccountApikey();
        expect(keyVal).toBe('123456789');
        expect(getSecretValueSpy).toHaveBeenCalled();
    });

    test('getLicensingApikey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getLicensingApikey();
        expect(keyVal).toBe('123456789');
        expect(getsecretValuespy].toHaveBeencCalledwith('LicensingwebApikey');
    });

    test('getRecaptchaapikey does not cache an error', async () => {
        const spyLogError = jest.spyOn(logger, 'error');
        let callCount = 0;
        getSecretValueSpy.mockImplementation(async () => {
            callCount++;
            if (callCount === 1) {
                throw new Error('Test Error'); I/ throw an error on the first call
            }
            return 'abcdo';
        });

        const keyVal1 = await keyVaultService.getRecaptchaApikey();
        const keyVal2 = await keyVaultService.getRecaptchaApikey();
        expect(spyLogError).toHaveBeenCalled();

        expect(keyVal1).toBe("');
        expect(keyVal2).toBe('abcdo');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 105. `InsuranceApp/src/services/_tests_/TokenService.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/TokenService.test.ts" type=".ts" size="1790" lines="43" chars="1790" startLine="18247" endLine="18293" -->
```ts
import { tokenService } from '../TokenService.js';
import { tokenManagementApiClient } from '../../utils/TokenManagementApiClient.js';

describe('TokenService Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    describe('refreshAccessToken', () => {
        test('delegates to tokenManagementApiClient', async () => {
            const mockTokens = { accessToken: 'access-123', refreshToken: 'refresh-456' };
            const spy = jest.spyOn(tokenManagementApiClient, 'refreshAccessToken').mockResolvedValueOnce(mockTokens);

            const result = await tokenService.refreshAccessToken('corr-id', 'refresh-token');

            expect(spy).toHaveBeenCalledWith('corr-id', 'refresh-token');
            expect(result).toEqual(mockTokens);
        });
    });

    describe('getTokenExpirationTime', () => {
        // Payload {"exp": 1234567890} base64-encoded => eyJleHAi0jEyMzQ1Njc40TB9
        const validToken = 'fakeheader.eyJleHAiOjEyMzQ1Njc4OTB9.fakesig';

        test('returns exp from a valid token', () => {
            const result = tokenService.getTokenExpirationTime(validToken);
            expect(result).toBe(1234567890);
        });

        test('throws on invalid JWT format (not 3 parts)', () => {
            expect(() => tokenService.getTokenExpirationTime('invalid.token')).toThrow('InvalidJWT token format');
        });

        test('throws when token does not contain exp claim', () => {
            // Payload {"sub": "user"} base64-encoded => eyJzdWIiOiJ1c2VyInO=
            const tokenWithoutExp = 'fakeheader.eyJzdWIiOiJ1c2VyInO.fakesig';
            expect(() => tokenService.getTokenExpirationTime(tokenWithoutExp).toThrow(
                'Token does not contain exp claim'
            );
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 106. `InsuranceApp/src/services/_tests_/VoiceSignatureService.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/_tests_/VoiceSignatureService.test.ts" type=".ts" size="12185" lines="273" chars="12185" startLine="18299" endLine="18575" -->
```ts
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
   ort type { VoiceSessionMetadata } from '../../models/voice/VoiceSessionMetadata.js';
   ort type {
    buildMapFromInsuranceAppDataFields as BuildMapFromInsuranceAppDataFields,
    reattachDataFieldsToInsuranceApplication as ReattachDataFieldsToInsuranceApplication,
} from '../../utils/InsuranceAppControllerUtils.js';

const insuranceAppControllerUtils = {
    buildMapFromInsuranceAppDataFields: jest.fn() as jest.MockedFunction<typeof BuildMapFromInsuranceAppDataFields>,
    reattachDataFieldsToInsuranceApplication: jest.fn() as jest.MockedFunction<
        typeof ReattachDataFieldsToInsuranceApplication
    "、
};

jest.unstable_mockModule('../../utils/InsuranceAppControllerUtils.js', () => insuranceAppControllerUtils);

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

            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
            const buildSpy = jest
                .spyOn(insuranceAppControllerUtils, 'buildMapFromInsuranceAppDataFields')
                .mockReturnValue(dataFieldsMap);
            const reattachSpy = jest
                .spyOn(insuranceAppControllerUtils, 'reattachDataFieldsToInsuranceApplication')
                .mockImplementation(() => ());
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);

            const result = await voiceSignatureService.updateVoiceSessionData(
                `test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42,
                defaultMetadata
            );

            expect(result).toEqual({
                success: true,
                metadata: {
                    correlationId: 'test-corr-id',
                    policyNumber: 'POL-123',
                    applicationId: 'APP-456',
                    productCode: 'PROD-789',
                    issueState: "WI',
                },
            });
            expect(buildSpy).toHaveBeenCalled();
            expect(reattachSpy).toHaveBeenCalled();
            expect(dataFieldsMap.get(dfi.VoiceSignatureCallbackStatus)?.value).toBe(
                VoiceSessionEventType.DocumentSignaturesComplete
            );
        });

        it('should return 500 error when insurance app is not found', async () => {
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo,
            const warnSpy = jest.spyOn(logger, `warn');

            const result = await voiceSignatureService.updateVoiceSessionData(
                `test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42,
                defaultMetadata
            );

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Unable to retrieve the insurance app provided!',
                },
            });
            expect(warnSpy).toHaveBeenCalled();
        });

        it('should return 500 error when updateInsuranceAppAsync returns count !== 1', async () "
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockInsuranceApp());
            e
                new Map<string, InsuranceAppDataValue>()
            );
            ttmentation
                () => (
            );
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(0);
            const errorSpy = jest.spyOn(logger, 'error');

            const result = await voiceSignatureService.updateVoiceSessionData(
                `test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42,
                defaultMetadata
            );

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Error Updating Insurance Application!',
                },
            });
            expect(errorSpy).toHaveBeenCalled();
        });

        it('should call ipaApiClient.updateVoiceSignature when voiceEventType is VoiceRecordingComplete', async () => {
            const app = mockInsuranceApp();
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
            jest.spyOn(insuranceAppControllerUtils, "buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            );
            jest.spyOn(insuranceAppControllerUtils, 'reattachDataFieldsToInsuranceApplication').mockImplementation(
                ()=>
            );
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
            const updateVoiceSigSpy = jest.spyOn(ipaapiClient, 'updateVoiceSignature').mockResolvedValue(undefined);

            const result = await voiceSignatureService.updateVoiceSessionData(
                `test-corr-id',
                VoiceSessionEventType.VoiceRecordingComplete,
                42,
                defaultMetadata
            );

            expect(result.success).toBe(true);
            expect(updateVoiceSigSpy).toHaveBeenCalledWith(
                app.externalAppId ?? '",
                expect.objectContaining({
                    voiceSigID: 42,
                    voiceSigSource: 'Twilio',
                    voiceSigDateTime: expect.any(String),
                }),
                `test-corr-id',
                expect.anything()
            );
        });

        it('should NOT call ipaApiClient.updateVoiceSignature when voiceEventType is not VoiceRecordingComplete', async () => {
            const app = mockInsuranceApp();
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(app);
            jest.spyOn(insuranceAppControllerUtils, "buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            );
            jest.spyOn(insuranceAppControllerUtils, 'reattachDataFieldsToInsuranceApplication').mockImplementation(
                ()=>
            );
            jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
            const updateVoiceSigSpy = jest.spyOn(ipaapiClient, 'updateVoiceSignature').mockResolvedValue(undefined);

            const result = await voiceSignatureService.updateVoiceSessionData(
                `test-corr-id',
                VoiceSessionEventType.DocumentSignaturesComplete,
                42,
                defaultMetadata
            );

            expect(result.success).toBe(true);
            expect(updateVoiceSigSpy).not toHaveBeenCalled();
        });
    });

    describe('getVoiceSessionData', () => {
        it('should return success with voice session status when all data fields are present', async()=>
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, '123'));
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessNumber,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, '1-800-555-1234')
            );
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessCode,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, '9876')
            );
            dataFieldsMap.set(
                dfi.VoiceSignatureCallbackStatus,
                new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus.'DocumentSignaturesComplete')
            );

            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockInsuranceApp());
            jest.spyOn(insuranceAppControllerUtils, "buildMapFromInsuranceAppDataFields').mockReturnValue(
                dataFieldsMap
            );

            const result = await voiceSignatureService.getVoiceSessionData('test-corr-id', 'APP-456');

            expect(result).toEqual({
                success: true,
                status: {
                    id:123,
                    phoneNumber: '1-800-555-1234',
                    accessCode: '9876',
                    eventStatus: 'DocumentSignaturesComplete',
                },
            });
        });

        it('should return 500 error when insurance app is not found', async () => {
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(undefined);

            const result = await voiceSignatureService.getVoiceSessionData('test-corr-id', 'APP-456');

            expect(result).toEqual({
                success: false,
                errorBody: {
                    httpStatusCode: 500,
                    error: 'Unable to retrieve the insurance app provided!',
                },
            });
        });

        it('should return 400 error when voice signature data fields are missing', async () => {
            jest.spyon(dlxTenantApiclient, 'getTenant').mockResolvedvalue(mockTenant();
            jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockInsuranceApp());
            jest.spyOn(insuranceAppControllerUtils, "buildMapFromInsuranceAppDataFields').mockReturnValue(
                new Map<string, InsuranceAppDataValue>()
            );

            const result = await voiceSignatureService.getVoiceSessionData('test-corr-id', 'APP-456`);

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

```
<!-- CODESCAN_FILE_END -->

---

### 107. `InsuranceApp/src/services/AgentService.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/AgentService.ts" type=".ts" size="7130" lines="166" chars="7130" startLine="18581" endLine="18750" -->
```ts
import NodeCache from 'node-cache';
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import { agentLicenseService, AgentLicenseResponse, AgentLicenseRequest } from 'ficus-integration-sdk';
import keyVaultService from './KeyVaultService.js';
import { AgentLicense } from '../models/AgentLicense.js';
import { productTypes } from '../utils/ProductTypes.js';
   ort type { LogData } from '../models/LogData.js';

// This service is responsible for retrieving and caching agent information (currently agent license validation).
Il The agent license validation is retrieved and cached in memory for future use.
// The cache is keyed by agent ID and has a TTL of 1 hour.
Il If the agent license validation is not found in the cache, it will be retrieved and cached for future use.

class AgentService {
    public clearCache(): void {
        this.kvCache.flushAll();
    }

    private licenseServiceConfiguring: Promise<void> I null = null;

    private readonly mockAgentIds = ['00000000', '28718']; // agent IDs that will bypass license validation for testing purposes

    private readonly kvCache = new NodeCache({
        stdTTL: 3600, // seconds
        checkperiod: 3600 * 1.5,
        maxkeys: -1, I/ no limit
        useClones: false, I/ return references instead of cloning
    });

    public async validateAgentLicense(
        agentId: string.
        state: string,
        productCode: string.
        logData: LogData
    ): Promise<AgentLicense> {
        const orgContractNumber = logData.orgContractNumber as string;
        const cacheKey = `${agentId}-${state}-license`;
        logger.debug('Verifying Agent License', { agentId, state, productCode, ...logData });

        const enableMockAgentLicenseBypass =
            (process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS ?? 'false').toLowerCase() === 'true';
        logger.debug(`Mock Enabled for Agent License Bypass: ${enableMockAgentLicenseBypass}`, logData);
        // mock agent license validation if explicitly enabled and a test agent ID is detected,
        // to allow testing AA experience without requiring real agent licenses.
        if (enableMockAgentLicenseBypass && this.mockAgentIds.includes(agentId)) {
            logger.warn('Mock agent ID detected, skipping license validation', {
                agentId,
                state,
                productCode,
                ...logData,
            });
            const agentLicense = new AgentLicense();
            agentLicense.agentId = agentId;
            agentLicense.orgContractNumber = orgContractNumber;
            agentLicense.state = state;
            agentLicense.productCode = productCode;
            agentLicense.validLicense = true;
            return agentLicense;
        }

        if (agentId && this.kvCache.has(cachekey)) {
            const cachedLicense = this.kvCache.get(cachekey) as AgentLicense I undefined;
            // only use the cached record if the validation parameters match, otherwise we willretrieve the agent license from the source and update the cache.
            if (cachedLicense?.orgContractNumber === orgContractNumber &&cachedLicense?.productCode === productCode) {
                logger.info('Agent License found in cache', {
                    agentId,
                    state: cachedLicense.state,
                    productCode: cachedLicense.productCode,
                    validLicense: cachedLicense.validLicense,
                    ...logData,
                });
                return cachedLicense;
            }
        }

        const agentLicense = new AgentLicense();

        if (agentId) {
            const agentLicenseResp = await this.fetchAgentLicense(agentId, state, productCode, logData);
            if (agentLicenseResp) {
                logger.info('Agent License validation retrieved from source', {
                    agentId,
                    state.
                    productCode,
                    validLicense: agentLicenseResp.validLicense.
                    ...logData,
                });
                agentLicense.agentId = agentId;
                agentLicense.orgContractNumber = orgContractNumber;
                agentLicense.state = state;
                agentLicense.productCode = productCode;
                agentLicense.validLicense = agentLicenseResp.validLicense;
            }
            this.kvCache.set(cachekey, agentLicense);
            return agentLicense;
        }
        return agentLicense;
    }

    private async fetchAgentLicense(
        agentId: string.
        state: string,
        productCode: string.
        logData: LogData
    ): Promise<AgentLicenseResponse I undefined> {
        const correlationId = logData.correlationId as string;

        if (!this.licenseServiceConfiguring) {
            this.licenseServiceConfiguring = (async () => {
                const licensingApiSubkey = await keyVaultService.getLicensingApikey();
                const tokenUser = process.env.AGENT_TOKEN_SERVICE_ACCOUNT;
                const tokenPwd = await keyVaultService.getAgentServiceAccountApikey();
                const tokenUrl =`${process.env.AGENT_TOKEN_API_HOST}${process.env.AGENT_TOKEN_API_BASE_PATH}`;
                const tokenSubscriptionkey = licensingApiSubkey;
                const providerLicenseUrl = process.env.AGENT_LIC_URL;
                const providerSubscriptionkey = licensingApiSubkey;

                agentLicenseService.configure(
                    tokenUser,
                    tokenPwd,
                    tokenUrl,
                    tokenSubscriptionkey.
                    providerLicenseUrl,
                    providerSubscriptionkey
                );
            })().catch((err) => {
                // Reset so the next request retries configuration
                this.licenseServiceConfiguring = null;
                throw err;
            });
        }
        await this.licenseServiceConfiguring;

        const licenseRequest: AgentLicenseRequest = {
            agentId,
            stateProvinceCode: state.
            productLineName: productTypes.Life,
            companyCode: AgentService.resolveAppointmentCompanyCode(productCode),
            requestingSystem: 'FICUS InsuranceApp',
            asOfDate: moment().format('YYYY-MM-DD'),
        };

        try {
            return await agentLicenseService.getAgentLicenseFromRequest(licenseRequest, correlationId);
        } catch (err) {
            logger.error('Failed to retrieve agent license', { agentId, state, productCode, err, ...logData });
            return undefined;
        }
    }

    // Following the same mapping logic as CAS for verifying agent licensing (which CAS runs for the initial agent) by
    // mapping AppointmentCompanyCode based on the product
    private static resolveAppointmentCompanyCode(productCode: string): string {
        switch (productCode) {
            case '2024 MSIWLALB':
            case '2020 MSIWLALB':
                return 'MEMLF';
            default:
                return 'CMFG';
        }
    }
}

export const agentService = new AgentService();

```
<!-- CODESCAN_FILE_END -->

---

### 108. `InsuranceApp/src/services/InsuranceAppService.ts`
   - CODESCAN FILE START path="InsuranceApp/src/services/InsuranceAppService.ts" type=".ts"
<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/InsuranceAppService.ts" type=".ts" size="83947" lines="1680" chars="83947" startLine="18756" endLine="20439" -->
```ts
/* eslint-disable class-methods-use-this, no-param-reassign */
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
import moment from 'moment';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { dlxUSPSApiClient } from '../utils/DlxUSPSApiClient.js';
import { ipaApiClient } from '../utils/InsuranceProviderAdapterApiClient.js';
import { dlxEncryptionApiClient } from '../utils/DlxEncryptionApiClient.js';
import { parseDollarString } from '../utils/Formatters.js';
import { insuranceAppUtils } from '../utils/InsuranceAppUtils.js';
import * as riderUtils from '../utils/riders/RiderUtils.js';
import { isFrequencyEqual } from '../utils/BillingUtility.js';
import {
    ADB_RIDER_MAX_COVERAGE_MULTIPLIER,
    ADB_RIDER_MIN_COVERAGE,
    RIDER_PRODUCT_CODE_ADB,
} from '../utils/Constants.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import { insuranceSegmentRepo } from '../repositories/InsuranceSegmentRepo.js';
import type { RequestContext } from '../utils/RequestContext.js';

class InsuranceAppService {
    Il called to determine if an SSN is considered valid.
    Il returns undefined if SSN is valid, otherwise text explaining why invalid
    public isValidSSN(ssn: string I undefined): string I undefined {
        const ssnDigits = ssn?.replace('-', *")?.replace('-', "")?.trim(): // strip two dashes if included and trim any whitespace

        if (undefined === ssnDigits Il ssnDigits.length === 0) {
            I/ missing or empty SSN field
            return 'Missing or empty SSN.';
        }

        if (ssnDigits.length !== 9 Il /Ald+$/.test(ssnDigits) === false) {
            I/ verify 9 digits
            return 'Invalid SSN is not 9 digits.';
        }

        if (ssnDigits.startsWith('9')) {
            I/ verify first digit not 9
            return 'Invalid SSN starts with a 9.';
        }

        if (ssnDigits === '123456789') {
            // verify is not 123456789
            return 'Invalid SSN sequential digits 1-9.';
        }

        if (ssnDigits.startsWith('666')) {
            I/ verify Area segment (first 3 digits) is not 666
            return 'Invalid SSN with Area segment 666.';
        }

        if (ssnDigits.startsWith('000')) {
            I/ verify Area segment (first 3 digits) is not 000
            return 'Invalid SSN with Area segment 000.';
        }

        if (ssnDigits.slice(3, 5) === '00') {
            I/ verify Group segment (4th & 5th digits) is not 00
            return 'Invalid SSN with Group segment 0O.';
        }

        if (ssnDigits.endsWith('0000'))(
            I/ verify Serial segment (6th - 9th digits) is not 0000
            return 'Invalid SSN with Serial segment 0000.';
        }

        // \1 matches the first capture group, so the pattern matches whether that first digit is repeated for the entire string.
        if (/^(\d)\1*$/.test(ssnDigits)) {
            I/ verify all digits are not the same value
            return 'Invalid SSN with single repeating digit.';
        }

        return undefined; // no message for valid SSN
    }

    l/ called to determine if first line of an address is considered valid (at least 1 alpha and 1 numeric character).
    Il returns undefined if Address Line is valid, otherwise text explaining why invalid
    public isValidAddressFirstLine(addrLine: string I undefined): string I undefined {
        const addr = addrLine?.trim(); // trim any whitespace

        if (undefined === addr Il addr.length === 0) {
            I/ missing or empty address line field
            return 'Missing or empty Address Line 1.';
        }

        if (/\d/.test(addr) !== true Il /[a-z]/i.test(addr) !== true) {
            return 'Address Line 1 requires both at least 1 alphabetic character and 1 numeric character.";
        }

        return undefined; // no message for valid Address Line
    }

    ll called to determine if an address line of an address is limited to only the allowed characters,
    //   alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens.
    Il returns undefined if Address Line is valid, otherwise text explaining why invalid
    public isAllowedAddressCharacters(addrLine: string I undefined): string I undefined {
        const addr = addrLine?.trim(); // trim any whitespace

        if (undefined I== addr && addr.length > 0) {
            // test if addr contains one or more (+$) char (^) not [a-z, A-Z, O-9, " ", apostrophe, "#", ".", "", "-"I, is not true
            I/ eslint-disable-next-line no-useless-escape
            if (/^[a-zA-Z0-9 "#.\/\-]+$/.test(addr) === false) {
                return 'Address Line contains invalid characters.';
            }
        }
        return undefined; // no message for valid Address Line
    }

    public isAllowedAccountCharacters(acctNo: string I undefined): string I undefined {
        const acct = acctNo?.trim(): // trim any whitespace

        if (undefined !== acct && acct.length > 0) {
            // test if acct contains one or more (+$) char (^) not [a-z, A-Z, O-9, "-"], is not true
            I/ eslint-disable-next-line no-useless-escape
            if (/^[a-zA-Z0-9\-]+$/.test(acct) =-- false) {
                return 'Account Number may only contain digits, letters, and dashes.';
            }
            const alphaNumAcctNo = acct.replace(/[^0-9a-z]/gi, "'); // strip all non-alphanumeric characters from account number, if any
            if (alphaNumAcctNo.length < 4 Il alphaNumAcctNo.length > 17) {
                return 'Account Number must be 4-17 characters.';
            }
            if (/^(0)\1+$/.test(alphaNumAcctNo)) {
                I/ test if all chars are "O"
                return "Account Number cannot be all O's.";
            }
        }
        return undefined; /I no message for valid Account Number
    }

    Il called to determine if phone number is valid (all digits are not the same value).
    Il returns undefined if phone number appears valid, otherwise text explaining why invalid
    public isValidPhoneNumber(phoneNumber: string I undefined): string I undefined {
        let phoneNum = phoneNumber?.trim():

        if (undefined I== phoneNum && phoneNum.length > 0) {
            I/ test if number contains one or more (+$) char (^) not 0-9, " ", ".", "-", "(",
            if (/^[0-9 .()-]+$/.test(phoneNum) === false) {
                return 'Phone Number contains invalid characters.';
            }
            phoneNum = phoneNumber.replace(/\D/g, *'): // strip all non-digits from phone number, if any
            if (/^(\d)\1+$/.test(phoneNum)) {
                I/ test if all chars are the same digit
                return 'Invalid Phone Number with all the same digits.';
            }
        }
        return undefined; // no message for valid Phone Number
    }

    public validateAppFields(
        opName: string,
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse I undefined {
        // validate ssn, if provided
        const ssn = requestBody?.applicant?.socialSecurityNumber;
        if (undefined !== ssn && ssn.length > 0) {
            const invalidSsnMsg = this.isValidSSN(ssn);
            if (undefined !== invalidSsnMsg) {
                logger.info('NOTE - Invalid SSN', { correlationId: corrId, message: invalidSsnMsg, opName }):
                return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_SSN', invalidSsnMsg)1);
            }
        }

        // validate Applicant Address Line 1 if provided
        const applicantAddrLine1 = requestBody?.applicant?.address1;
        if (undefined !== applicantAddrLine1 & applicantAddrLine1.length > 0) {
            const invalidAppAddrLine1Msg = this.isValidAddressFirstLine(applicantAddrLine1):
            if (undefined !== invalidAppAddrLine1Msg) {
                logger.info('NOTE - Invalid Applicant Addr Line 1', {
                    correlationId: corrId.
                    message: invalidAppAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_FIRST_LINE',
                        invalidAppAddrLine1Msg,
                         'applicant.address1'
                    ),
                ]);
            }
        }

        I/ verify address lines only contain allowed characters
        if (undefined !== applicantAddrLine1 && applicantAddrLine1.length > 0) {
            const invalidAppAddrLine1Msg = this.isAllowedAddressCharacters(applicantAddrLine1);
            if (undefined !== invalidAppAddrLine1Msg) {
                logger.info('NOTE - Invalid Applicant Addr Line 1', {
                    correlationId: corrId.
                    message: invalidAppAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS',
                        invalidAppAddrLine1Msg,
                         'applicant.address1'
                    ),
                ]);
            }
        }
        const applicantAddrLine2 = requestBody?.applicant?.address2;
        if (undefined !== applicantAddrLine2 && applicantAddrLine2.length > 0) {
            const invalidAppAddrLine2Msg = this.isAllowedAddressCharacters(applicantAddrLine2);
            if (undefined !== invalidAppAddrLine2Msg) {
                logger.info('NOTE - Invalid Applicant Addr Line 2', {
                    correlationId: corrId.
                    message: invalidAppAddrLine2Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS',
                        invalidAppAddrLine2Msg,
                         'applicant.address2'
                    ),
                ]);
            }
        }

        // validate phone number
        const phoneNum = requestBody?.applicant?.phoneNumber;
        if (undefined I== phoneNum && phoneNum.length > 0) {
            const invalidPhoneMsg = this.isValidPhoneNumber(phoneNum);
            if (undefined !== invalidPhoneMsg) {
                logger.info('NOTE - Invalid Applicant Phone Number', {
                    correlationId: corrId,
                    message: invalidPhoneMsg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError('ERR_INVALID_APPLICANT_PHONE', invalidPhoneMsg, 'applicant.phoneNumber'),
                ]);
            }
        }

        I/ if an email address for the applicant was provided, verify it is valid
        const emailAddr = requestBody?.applicant?.emailAddress;
        if (undefined !== emailAddr && emailAddr.length ≥ 0 && Ithis.isValidEmail(emailAddr, corrId))(
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_INVALID_EMAIL_ADDRESS', 'Invalid Email Address', 'applicant.emailAddress').
            ]];
        }

        // validate Secondary Addressee Address Line 1 if provided
        const secondaryAddrLine1 = requestBody?.secondaryAddressee?.address1;
        if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
            const invalidSecondaryAddrLine1Msg =this.isValidAddressFirstLine(secondaryAddrLine1);
            if (undefined !== invalidSecondaryAddrLine1Msg) {
                logger.info('NOTE - Invalid Secondary Addressee Addr Line 1', {
                    correlationId: corrId,
                    message: invalidSecondaryAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                        'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_FIRST_LINE',
                        invalidSecondaryAddrLine1Msg.
                         'secondaryAddressee.address1'
                    ),
                ]);
            }
        }

        I/ verify Secondary Addressee address lines only contain allowed characters
        if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
            const invalidSecAddrLine1Msg = this.isAllowedAddressCharacters(secondaryAddrLine1);
            if (undefined !== invalidSecAddrLine1Msg) {
                logger.info('NOTE - Invalid Secondary Addressee Addr Line 1', {
                    correlationId: corrId.
                    message: invalidSecAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_CHARACTERS',
                        invalidSecAddrLine1Msg,
                         'secondaryAddressee.address1'
                    ),
                ]);
            }
        }
        const secondaryAddrLine2 = requestBody?.secondaryAddressee?.address2;
        if (undefined !== secondaryAddrLine2 && secondaryAddrLine2.length > 0) {
            const invalidAppAddrLine2Msg = this.isAllowedAddressCharacters(secondaryAddrLine2);
            if (undefined !== invalidAppAddrLine2Msg) {
                logger.info('NOTE - Invalid Secondary Addressee Addr Line 2', {
                    correlationId: corrId.
                    message: invalidAppAddrLine2Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_CHARACTERS',
                        invalidAppAddrLine2Msg,
                         'secondaryAddressee.address2'
                    ),
                ]);
            }
        }

        // validate Secondary Addressee phone number
        const secPhoneNum = requestBody?.secondaryAddressee?.phoneNumber;
        if (undefined !== secPhoneNum && secPhoneNum.length > 0) {
            const invalidSecPhoneMsg = this.isValidPhoneNumber(secPhoneNum);
            if (undefined !== invalidSecPhoneMsg) {
                logger.info('NOTE - Invalid Secondary Addressee Phone Number', {
                    correlationId: corrId.
                    message: invalidSecPhoneMsg.
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_PHONE',
                        invalidSecPhoneMsg,
                         'secondaryAddressee.phoneNumber*
                    ),
                ]);
            }
        }

        return undefined;
    }

    public validateRiderFields(
        opName: string,
        corrId: string,
        requestBody: any,
        quote: any.
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse I undefined {
        // Validate Rider Coverages, if provided
        const riders = requestBody?.riders;
        const coverage = requestBody?.coverageAmount Il requestBody?.coverage Il requestBody?.chosenqQuote?.coverage;
        if (undefined !=- riders) {
            for (let riderIdx = O; riderIdx < riders.length; riderIdx++) {
                I/ if rider info is provided, non-empty rider productCode is required
                const riderProductCode = riders[riderIdx].productCode?.trim();
                if (undefined === riderProductCode Il riderProductCode.length === 0) {
                    logger.info('NOTE - Missing rider "productCode"', {
                        correlationId: corrId,
                        rider: riders[riderIdx] productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INVALID_RIDER_PRODUCT_CODE',
                            'Missing rider "productCode".',
                            "riders[${riderIdx}].productCode"
                        ],
                    ]);
                }

                const riderQuote = riderUtils.findRiderQuote(quote, riderProductCode);
                if (undefined === riderQuote) {
                    logger.info('NOTE - Invalid rider "productCode"', {
                        correlationId: corrId,
                        rider: riders[riderIdx] productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INVALID_RIDER_PRODUCT_CODE',
                            'Missing or Invalid rider "productCode".',
                            "riders[${riderIdx}].productCode"
                        ],
                    ]);
                }
                if (IriderQuote.isEligible) {
                    logger.info(`NOTE - Ineligible for rider "${(riders[riderIdx].productcode}"", {
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INELIGIBLE_RIDER_PRODUCT_CODE',
                            "Ineligible rider "${riders[riderIdx].productCode}".',
                            'riders[${riderIdx}].productCode'
                        ],
                    ]);
                }

                I/ if rider info is provided, non-empty rider name is required
                const riderName = riders[riderIdx].name?.trim();
                if (undefined === riderName Il riderName.length === 0) {
                    logger.info('NOTE - Missing rider "name"', {
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INVALID_RIDER_NAME'.
                            "Missing rider "name" for "S{riders[riderIdx].productCode}".',
                            'riders[${riderIdx}].name'
                        ],
                    ]);
                }

                I/ if rider info is provided, non-empty integer coverage amount, is required
                const riderCoverage = riders[riderIdx].coverage;
                if (undefined ==- riderCoverage Il (undefined I== riderCoverage &&INumber.isInteger(riderCoverage))) {
                    logger.info('NOTE - Missing or invalid rider "coverage" amount', {
                        correlationId: corrId,
                        riderCoverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INVALID_RIDER_COVERAGE',
                            'Missing or Invalid rider "coverage" amount of ${riderCoverage ??"???'} for "${riders[riderIdx].productCode}". Must be an integer value.',
                            "riders[${riderIdx}].coverage'
                        ],
                    ]);
                }
                I/ if rider info is provided, positive coverage amount, is required
                if (undefined I== riderCoverage && riderCoverage < 0) {
                    logger.info('NOTE - Negative rider "coverage" amount', {
                        correlationId: corrId,
                        riderCoverage,
                        coverage.
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_RIDER_COVERAGE_NEGATIVE',
                            'Rider "coverage" of ${riderCoverage} for "${riders[riderIdx].productCode}" must a positive integer value.',
                            "riders[${riderIdx}].coverage'
                        ],
                    ]);
                }
                I/ if rider info is provided, coverage amount must be greater than or equal to the minimum coverage amount for the rider
                const isAdb = riderProductCode.toLocaleUpperCase() === RIDER_PRODUCT_CODE_ADB;
                const baseCoverageAmount = Number.isInteger(Number(coverage)) ?Number(coverage) : 0;
                const riderMinCoverage = isAdb
                    ? Math.max(ADB_RIDER_MIN_COVERAGE, baseCoverageAmount)
                    : riderQuote?.minimumCoverageAmount;
                if (undefined I== riderCoverage && undefined !== riderMinCoverage &&riderCoverage < riderMinCoverage) {
                    logger.info('NOTE - Rider "coverage" amount below minimum', {
                        correlationId: corrId,
                        riderCoverage,
                        riderMinCoverage,
                        coverage.
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_RIDER_COVERAGE_BELOW_MINIMUM',
                            "Rider "coverage" of ${riderCoverage} for "${riders[riderIdx].productCode}" must be at least "${riderMinCoverage}".'.
                            "riders[${riderIdx}].coverage'
                        ],
                    ]);
                }
                I/ if rider info is provided, coverage amount must be less than or equal to themaximum coverage amount for the rider
                const riderMaxCoverage =
                    isAdb && baseCoverageAmount > 0
                        ? baseCoverageAmount * ADB_RIDER_MAX_COVERAGE_MULTIPLIER
                        : riderQuote?.maximumCoverageAmount;
                if (undefined I== riderCoverage && undefined !== riderMaxCoverage &&riderCoverage > riderMaxCoverage) {
                    logger.info('NOTE - Rider "coverage" amount above maximum', {
                        correlationId: corrId,
                        riderCoverage,
                        riderMaxCoverage,
                        coverage.
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_RIDER_COVERAGE_ABOVE_MAXIMUM',
                            "Rider "coverage" of ${riderCoverage} for "${riders[riderIdx].productCode}" must not be above "${riderMaxCoverage}".`,
                            "riders[${riderIdx}].coverage"
                        ],
                    ]);
                }

                I/ determine the monthly premium for the rider coverage amount specified
                let riderCoverageFound = false;
                let riderPremium: number I undefined;
                const frequency = (
                    requestBody?.billingFrequency Il
                    requestBody?.chosenPremium?.frequency Il
                    "Monthly'
                ).toLocaleLowerCase();
                const riderCoverageOptions = riderUtils.getRiderCoverageOptionsForClass(
                    riderQuote,
                    insuranceAppUtils.getUnderwritingClass(dataFieldsMap)
                );
                I/ find the quote coverage option that matches the rider coverage amount
                for (let coverageOptionIdx = O; coverageOptionIdx < riderCoverageOptions?.length; coverageOptionIdx++) {
                    if(
                        riderCoverageOptions[coverageOptionIdx].coverage ==- undefined
                            ? isFrequencyEqual(
                                  (riderCoverageOptions[coverageOptionIdx].billingFrequency ??**).toLocaleLowerCase().
                                  frequency
                              )
                            : riderCoverage === riderCoverageOptions[coverageOptionIdx].coverage
                    ) {
                        Il find the premium for the quote coverage option
                        const premiums =
                            riderCoverageOptions[coverageOptionIdx] premium ??
                            riderCoverageOptions[coverageOptionIdx].coveragePremiums;
                        for (let premiumIdx = 0; premiumIdx < premiums?.length; premiumIdx++) {
                            if(
                                premiums[premiumIdx] frequency ==- undefined
                                    ? riderCoverage === premiums[premiumIdx].coverage
                                    : isFrequencyEqual(
                                          premiums[premiumIdx].frequency?.toLocaleLowerCase() ·、
                                          frequency
                                      )
                            ) {
                                I/ save the premium amount for the quote coverage option that matches the rider coverage amount
                                riderPremium = premiums[premiumIdx].amount ??premiums[premiumIdx] premium;
                                break;
                            }
                        }
                        riderCoverageFound = true;
                        break;
                    }
                }

                Il if rider coverage amount was not found in the quote, return an error
                if (undefined I== riderCoverage && IriderCoverageFound) {
                    logger.info('NOTE - Rider "coverage" amount not in quote', {
                        correlationId: corrId,
                        riderCoverage,
                        coverage.
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                            'ERR_INVALID_RIDER_COVERAGE_AMOUNT',
                            "Invalid rider "coverage" amount of ${riderCoverage ?? '???'} for "${riders[riderIdx].productCode}".",
                            "riders[${riderIdx}].coverage'
                        ],
                    ]);
                }

                I/ convert numeric rider monthly premium amount to a string formatted as currency
                const riderPremiumStr =
                    riderPremium?.toLocaleString('en-US', { style: 'currency', currency: 'USD'}) ?? '?.??';

                I/ add rider data to the application data fields map
                this.setMapValue(dataFieldsMap, dfi.RiderName(riderIdx), riderName);
                this.setMapValue(dataFieldsMap, dfi.RiderProductCode(riderIdx), riderProductCode):
                this.setMapValue(dataFieldsMap, dfi.RiderCoverage(riderIdx), '${riderCoverage}"); I/ convert int to string
                this.setMapValue(dataFieldsMap, dfi.RiderPremium(riderIdx), riderPremiumStr);
                this.setMapValue(dataFieldsMap, dfi.RiderSelected(riderIdx), 'true');
            }
        }
        return undefined;
    }

    public verifyRequiredAppFields(
        opName: string,
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse I undefined {
        const productCode =
            requestBody?.productCode II requestBody?.insuranceProductCode Il requestBody?.chosenqQuote?.productCode;
        const cuContractNumber = requestBody?.creditUnion?.contractNumber Il requestBody?.contractNumber;
        const stateAbbr =
            requestBody?.applicant?.state Il requestBody?.stateAbbr Il requestBody?.quoteRequest?.stateAbbr;
        const zipCode = requestBody?.applicant?.postalCode Il requestBody?.zipCode;
        let sex = requestBody?.applicant?.gender Il requestBody?.sexAtBirth Il requestBody?.quoteRequest?.sexAtBirth;
        let dob =
            requestBody?.applicant?.dateOfBirth II requestBody?.dateOfBirth Il requestBody?.quoteRequest?.dateOfBirth;
        const coverage = requestBody?.coverageAmount Il requestBody?.coverage Il requestBody?.chosenqQuote?.coverage;
        const appExperience = requestBody?.appExperience;

        // check product code is provided
        if (undefined === productCode) {
            logger.warn('${opName} - missing or invalid productCode', {
                correlationId: corrId,
                cuContractNumber,
                productCode,
            }];
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_INVALID_PRODUCT_CODE', 'Missing or Invalid productCode.', 'productCode').
            ]];
        }

        I/ check that contract number is 8 char, if provided
        if (undefined !== cuContractNumber && cuContractNumber.length !== 0 &&cuContractNumber.length !== 8) {
            logger.warn('${opName} - invalid contract number (must be 8 digits)', {
                correlationId: corrId,
                cuContractNumber,
            }];
            return responseBuilder.BadRequest(res, [
                new ApiError(
                    "ERR_INVALID_CONTRACT_NUMBER',
                    'Invalid Contract Number. Must be 8 characters.',
                    'contractNumber'
                ),
            ]];
        }

        I/ check stateAbbr or zipCode is provided
        if (IstateAbbr && IzipCode)f

















































































































































































































































































































































































































































































































































































































































































































































































































































































































































































































































































































```
<!-- CODESCAN_FILE_END -->

---

### 109. `InsuranceApp/src/services/KeyVaultService.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/KeyVaultService.ts" type=".ts" size="1303" lines="39" chars="1303" startLine="20445" endLine="20487" -->
```ts
import { getCached, getSecretValue, logger } from 'cmfg-dlx-common';

const keysCacheDuration = '1d';

const getCachedSecretValue = async (key: string): Promise<string> => {
    try {
        const cachedValue = await getCached<string>(
            key,
            async ()=> {
                try {
                    const apikey = await getSecretValue(key);
                    logger.info('Secret $(key) retrieved from key vault'");
                    return apikey;
                } catch (error: unknown) {
                    logger.error(`Unable to get secret ${key} from Azure Key Vault`);
                    throw error;
                }
            },
            keysCacheDuration
        );
        return cachedValue;
    }catch {
        return **;
    }
};

class KeyVaultService {
    public getAgentServiceAccountApikey = getCachedSecretValue.bind(this.`${process.env.AGENT_TOKEN_SERVICE_ACCOUNT}`);

    public getPaymentsAPIKey = getCachedSecretValue.bind(this, 'Payments-APIKey');

    public getLicensingApikey = getCachedSecretValue.bind(this, 'LicensingWebApikey');

    public getRecaptchaApikey = getCachedSecretValue.bind(this, 'Recaptchaapikey');
}

const keyVaultService = new KeyVaultService();
export default keyVaultService;

```
<!-- CODESCAN_FILE_END -->

---

### 110. `InsuranceApp/src/services/TokenService.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/TokenService.ts" type=".ts" size="874" lines="25" chars="874" startLine="20493" endLine="20521" -->
```ts
import { tokenManagementApiClient } from '../utils/TokenManagementApiClient.js';

class TokenService {
    public static async refreshAccessToken(
    `   correlationId: string.
        refreshToken: string
    ): Promise<{ accessToken: string; refreshToken: string }> {
        return tokenManagementApiClient.refreshAccessToken(correlationId, refreshToken);
    }

    public static readonly getTokenExpirationTime = (token: string): number => {
        const tokenParts = token.split('.');
        if (tokenParts.length !== 3) {
            throw new Error('Invalid JWT token format');
        }
        const payload = JSON.parse(Buffer.from(tokenParts[1], 'base64').toString('utf-8'));
        if (Ipayload.exp) {
            throw new Error('Token does not contain exp claim');
        }
        return payload.exp;
    };
}

export const tokenService = TokenService;

```
<!-- CODESCAN_FILE_END -->

---

### 111. `InsuranceApp/src/services/VoiceSignatureService.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/services/VoiceSignatureService.ts" type=".ts" size="6084" lines="158" chars="6084" startLine="20527" endLine="20688" -->
```ts
import moment from 'moment';
import { logger } from 'cmfg-dlx-common';
import type { UpdateVoiceSessionCallbackResponse } from '../models/voice/UpdateVoiceSessionCallbackResponse.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';
import * as insuranceAppControllerUtils from '../utils/InsuranceAppControllerUtils.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { VoiceSessionMetadata } from '../models/voice/VoiceSessionMetadata.js';
import { VoiceSessionEventType } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';
   ort type { GetCurrentVoiceEventStatusReponse } from
   /models/voice/GetCurrentVoiceEventStatusResponse.is':

export const updateVoiceSessionData = async (
    corrId: string.
    voiceEventType: VoiceSessionEventType,
    voiceSessionId: number,
    voiceMetadata: VoiceSessionMetadata
): Promise<UpdateVoiceSessionCallbackResponse> => {
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
    const logData = {
        correlationId: corrId,
        tenantId,
        schema.
        voiceEventType,
        voiceSessionId,
        voiceMetadata,
    };

    logger.info('INFO - Updating Voice SessionData', logData);

    const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
        corrId,
        schema.
        voiceMetadata.applicationId,
        tenantId
    ];

    if (undefined === insuranceApp) {
        logger.warn("WARN - updateVoiceSessionData: Unable to retrieve insurance app', {
            insuranceAppId: voiceMetadata.applicationId,
            ...logData,
        });
        return {
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Unable to retrieve the insurance app provided!',
            },
        };
    }

    Il Actually retrieve the current data field mapping, and then update it
    const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
    dataFieldsMap.set(
        dfi.VoiceSignatureCallbackStatus,
        new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, voiceEventType)
    ];

    dataemugatdatevoicesessionData:DataFiedMapafter udatel

    // reattach data fields to insurance application
    insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

    const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
    const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, 'TruStage', now);
    if (cnt |== 1) {
        logger.error('ERROR - updateVoiceSessionData: Cannot update Insurance Application with
            correlationId: corrId,
            tenantId,
            schema,
            insuranceAppId: insuranceApp.insuranceAppId,
        });
        return {
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Error Updating Insurance Application!',
            },
        };
    }

    the caliending the voice signature to CAS when we receive the voiceRecordingcomplete event from
    if (voiceEventType === VoiceSessionEventType.VoiceRecordingComplete) {
        logger.info(
            'INFO - updateVoiceSessionData: VoiceRecordingComplete received, sending voice signature to CAS',
            logData
        );

        const request = {
            voiceSigID: voiceSessionId,
            voiceSigSource: 'Twilio',
            voiceSigDateTime: moment(new Date().format('YY-MM-DDTHH:mm:ss.SSSZ'),
        };
        await ipaapiClient.updateVoiceSignature(insuranceApp.externalAppId ?? '', request, corrId, logData);
    }
    return {
        success: true,
        metadata: {
            correlationId: corrId,
            ...voiceMetadata,
        },
    };
};

export const getVoiceSessionData = async (
    corrId: string.
    insuranceAppId: string
): Promise<GetCurrentVoiceEventStatusReponse> => {
    const { id: tenantId, tenantSchema: schema } = await dlxTenantapiClient.getTenant(corrId);
    const logData = {
        correlationId: corrId,
        tenantId,
        schema.
        insuranceAppId,
    };

    logger.info('INFO - Updating Voice SessionData', logData);

    const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(corrId, schema, insuranceAppId, tenantId);

    if (undefined === insuranceApp) {
        logger.warn("WARN - updateVoiceSessionData: Unable to retrieve insurance app', {insuranceAppId, ...logData });
        return {
            success: false,
            errorBody: {
                httpStatusCode: 500,
                error: 'Unable to retrieve the insurance app provided!',
            },
        };
    }

    const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
    const id = dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? '';
    const phoneNumber = dataFieldsMap.get(dfi.VoiceSignatureAccessNumber)?.value;
    const accessCode = dataFieldsMap.get(dfi.VoiceSignatureAccessCode)?.value;
    const eventStatus = dataFieldsMap.get(dfi.VoiceSignatureCallbackStatus)?.value;

    if (undefined === id || undefined === phoneNumber || undefined === accessCode || undefined === eventStatus) {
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
            eventStatus: eventStatus as VoiceSessionEventType.
        },
    };
};

```
<!-- CODESCAN_FILE_END -->
