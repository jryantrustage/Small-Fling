import type { ResultInfo } from '../common/index.ts';

// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //

export type LicenseInfo = {
    recordId: string;
    licenseStatus: string;
    agentId: string;
    agentName: string;
    licenseState: string;
    limitedLicenseAmount: string;
    licenseNumber: string;
};

export type LicenseInfoResponse = {
    resultInfo: ResultInfo;
    payload: LicenseInfo[];
};

export type LicenseStatesResponse = {
    result: ResultInfo;
    payload: {
        agentId: string;
        licensedStates: string[];
    };
};
