import path from 'node:path';

import type {
    LicenseInfoResponse,
    LicenseStatesResponse,
} from '#src/entities/Agent/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/agent');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

function getLicenseInfo(_agentId: string): Promise<LicenseInfoResponse> {
    return MockRepo.readResponse<LicenseInfoResponse>(RESPONSE_DIR, 'getLicenseInfo.json');
}

function getLicenseStates(_agentId: string): Promise<LicenseStatesResponse> {
    return MockRepo.readResponse<LicenseStatesResponse>(RESPONSE_DIR, 'getLicenseStates.json');
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    getLicenseInfo,
    getLicenseStates,
} as const;
