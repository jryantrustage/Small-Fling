import path from 'node:path';

import type { OrganizationInfoResponse } from '#src/entities/Organization/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/organization');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

/**
 * Get organization info by contract number.
 */
function getOne(_organizationNumber: string): Promise<OrganizationInfoResponse> {
    return MockRepo.readResponse<OrganizationInfoResponse>(
        RESPONSE_DIR,
        'getOrganizationInfo.json',
    );
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    getOne,
} as const;
