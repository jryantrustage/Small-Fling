import type { ResultInfo } from '../common/index.ts';

// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //

export type OrganizationInfo = {
    contractNumber: string;
    marketingName: string;
    operationalName: string;
    legalName: string;
    mailPrimaryLine: string;
    mailCity: string;
    mailStateAbbreviation: string;
    mailZip: string;
    webAddress: string;
    phoneNumber: string;
    faxNumber: string;
    organizationType: string;
};

export type OrganizationInfoResponse = {
    resultInfo: ResultInfo;
    payload: OrganizationInfo;
};
