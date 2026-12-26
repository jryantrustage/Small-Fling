import type { ResultInfo } from "../common/index.ts";


/ TYPES//


export type LicenseInfo = {
    recordId: string;
    licensestatus: string;
    agentId: string;
    agentName: string;
    licensestate: string;
    limitedLicenseAmount: string;
licenseNumber: string;


export type LicenseInfoResponse =
    resultInfo: ResultInfo;
    payload: LicenseInfo[];


export type LicensestatesResponse =
    result: ResultInfo;
payload: {
        agentId: string;
        licensedstates: string[];
    };
