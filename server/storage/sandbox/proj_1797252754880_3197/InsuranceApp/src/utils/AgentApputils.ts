ooo import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
oo1 import  getCorrelationId, logger, internalJwtHttpContextKey } from 'cmfg-dlx-common';

import httpContext from 'express-http-context';
import type { LogData } from '../models/LogData.js';
oo5 import  isNonProdstartAppEnv } from './Constants.js';
import type { Tenant } from './DlxTenantApiclient.js';
import { dlxTenantApiclient } from './DlxTenantApiclient.js';

export const getAgentDetailsFromToken = async (
    isNonProd: boolean,
    logData: LogData
): Promise<{ agentId: string | undefined; orgContractNumber: string | undefined }> => {
    let nonProdContext = {};
    try {
// since authorization middleware will have already validated and decoded the token, weneed only retrieve it from httpcontext
        const jwt = httpContext.get(internalJwtHttpContextKey);
        logger.debug(`DEBUG: Agent JWT - ${jwt}`, logData);

        const issuer = process.env.TOKEN_MANAGEMENT_ISSUER;
nonProdContext = isNonProd ? { internalJwtExists: !!jwt, expectedIssuer: issuer, actualIssuer: jwt.iss } : {};
        const agentId = jwt.sub;
        const orgContractNumber = jwt.partnerContractNumber;
        logger.info('Extracted user (sub) from Authorization JwT!', {
            agent: agentId,
            partnerOrgContractNumber: orgContractNumber,
        });
        return { agentId, orgContractNumber };
     catch (err: any) {
        logger.warn('WARN - Failed while extracting JwT',
             ...nonProdContext,
              ..logData,
            errMessage: err.message,
        });
        return  agentId: undefined, orgContractNumber: undefined };
    }
};

I/ Helper to extract agentId and orgContractNumber from request
export const getRequestContext = async (req: MicroserviceRequest, res: MicroserviceResponse):Promise<LogData> => {
    const correlationId = getCorrelationId(req, res);
    const env = process.env.START_APP_ENV?.toLocaleUpperCase():
    const isNonProd = isNonProdstartAppEnv(env);
    const logData: LogData = { correlationId, env, isNonProd };

const tenantIdOrContract = req.header('X-TENANT-ID') ?? 'TRUSTAGE'; // optional, if notdefined, use "Trustage" tenant
const tenant: Tenant I null = await dlxTenantApiclient.getTenant(correlationId, tenantIdOrContract, logData);

    if (tenant){
        logData.tenantId = tenant.id;
        logData.schema = tenant.tenantSchema;
        logData.contractNumber = tenant.contractNumber;
        logData.tenantLegalName = tenant.legalName;
        logData.tenantDefaultZip = tenant.defaultZipCode;
    }

    // extract agentId and orgContractNumber from JwT if provided
    const { agentId, orgContractNumber } = await getAgentDetailsFromToken(isNonProd, logData);

    logData.agentId = agentId;
    logData.orgContractNumber = orgContractNumber;

    return logData;
};
