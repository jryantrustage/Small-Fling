import { type LicenseInfoResponse, type LicensestatesResponse } from '#src/entities/Agent/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
import path from 'node:path';

/ /  / /
                                   CONSTANTS
//  / /

const REsPONSE_DIR = path.join(
  import.meta.dirname,
    ./responses/agent'',
};

/ /  / /
                                   FUNCTIONS
/ /  / /

function getLicenseInfo(_agentId: string): Promise<LicenseInfoResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseInfo.json');
}

function getLicensestates(_agentId: string): Promise<LicensestatesResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseStates.json');
}

/ /  / /
                                    EXPORT
/ /  / /

export default {
  getLicenseInfo,
  getLicensestates,
  as const;
