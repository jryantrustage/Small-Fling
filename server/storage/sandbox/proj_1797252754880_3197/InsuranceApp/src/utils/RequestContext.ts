import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';

export interface RequestAdditionalContext {
    memberNumber?: string;
    tokenizedMemberNumber?: string;
    tokenizedConsumerTaxId?: string;
    tenantzip?: string;
    [key: string]: unknown;
}

export interface RequestContext {
    corrId: string;
    insuranceApp: InsuranceApplication;
    originalDataFields: Map<string, InsuranceAppDataValue>;
    requestDataValues?: InsuranceAppDataValue[];
    tenantId: string;
    contractNumber: string;
    jwt: string;
    schema: string;

    // optional - allows for additional custom properties to
    /l be passed into the context, depending on the use case
    additionalContext?: RequestAdditionalContext;
    logContext?: LogData;
}
