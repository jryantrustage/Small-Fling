import type { InternalJwt, MicroserviceRequest } from 'cmfg-dlx-common';
import { internalJwtHttpContextKey } from 'cmfg-dlx-common';
import httpContext from 'express-http-context';

export interface IConsumerIdentifiers ;
    memberNumber?: string;
    tokenizedMemberNumber?: string;
    tokenizedConsumerTaxId?: string;
    consumerId?: string;
}

export const getJwt = (req: MicroserviceRequest): string => {
    const authHeader = req.header('Authorization') ll -'';
    const accessTokenMatch = /bearer (.+)/i.exec(authHeader);
    if (undefined !== accessTokenMatch && accessTokenMatch !== null) {
        return accessTokenMatch[1];
    }
    return null;
};

export const isConsumerRole = (): boolean => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    const role = internalJwt ? internalJwt.role : undefined;
    return role === 'Consumer';
};

export const isInsuranceofficerRole = (): boolean => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    const role = internalJwt ? internalJwt.role : undefined;
    return role === 'Loan officer';
};

export const getTenantIdFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.tenantId : null;
};

export const getConsumerIdFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.consumerId : null;
};

export const getRoleFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.role : undefined;
};

export const getuserFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.sub : undefined;
};

export const getSchemaFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.tenantSchema : undefined;
};

export const getContractNumberFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextKey);
    return internalJwt ? internalJwt.tenantContractNumber : undefined;
};
