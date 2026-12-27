import type { OrganizationInfoResponse } from '#src/entities/Organization/types.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
import path from 'node:path';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //


const RESPONSE_DIR = path.join(
  import.meta.dirname,
  '../responses/organization',
);

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

/**
 * Get all users.
 */
function getOne(_organizationNumber: string): Promise<OrganizationInfoResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getOrganizationInfo.json');
}

// ========================================================================= //
//                                  EXPORT                                   //
// ========================================================================= //

export default {
  getOne,
} as const;
 