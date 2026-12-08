import type { ResultInfo } from '../common/index.ts';

// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //

export type FinancialInstitution = {
    routingNumber: string;
    name: string;
    addressLine1: string;
    city: string;
    state: string;
    postalCode: string;
    phoneNumber: string;
};

export type FinancialInstitutionResponse = {
    result: ResultInfo;
    payload: FinancialInstitution;
};

export type MetadataResponse = {
    result: ResultInfo;
    payload: {
        contractNumber: string;
        partnerCode: string;
        displayName: string;
    };
};

export type CarriersResponse = {
    result: ResultInfo;
    payload: string[];
};
