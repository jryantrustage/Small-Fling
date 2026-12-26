import { type LicenseInfoResponse, type LicenseStatesResponse } from '#src/entities/Agent/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
import path from 'node:path';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(
  import.meta.dirname,
  '../responses/agent',
);

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

function getLicenseInfo(_agentId: string): Promise<LicenseInfoResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseInfo.json');
}

function getLicenseStates(_agentId: string): Promise<LicenseStatesResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseStates.json');
}

// ========================================================================= //
//                                  EXPORT                                   //
// ========================================================================= //

export default {
  getLicenseInfo,
  getLicenseStates,
} as const;
