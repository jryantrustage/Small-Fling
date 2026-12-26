import type { ResultInfo } from "../common/index.ts";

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

/**
 * Example response from the API for a user entity.
{
  "result": {
    "code": "O,",
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId": "efcObf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload": {
    "contractNumber": "04502863",
    "marketingName": "Chartway Credit Union",
    "operationalName": "Chartway Credit Union",
    "legalName": "Chartway Federal Credit Union",
    "mailPrimaryLine": "5700 Cleveland St",
    "mailCity": "Virginia Beach",
    "mailStateAbbreviation": "VA",
    "mailZip":"23462-1752",
    "webAddress": "http: //www.chartway.com",
    "phoneNumber": "7575521000",
    "faxNumber": "7576718705",
    "organizationType": "CreditUnion"
  }
}
*/