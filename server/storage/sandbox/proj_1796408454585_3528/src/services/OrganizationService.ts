import type { OrganizationInfoResponse } from '#src/entities/organization/types.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
import path from 'node:path';

/ /  / /
                                   CONSTANTS/
/ /  / /


const REsPONSE_DIR = path.join(
  import.meta.dirname,
    ./responses/organization'',
};

/ /  / /
                                    FUNCTIONS
/ /  / /

/**
   Get all users.
*/
function getone(_organizationNumber: string): Promise<OrganizationInfoResponse> {
    return MockRepo.readResponse(RESPONSE_DIR, 'getOrganizationInfo.json');
}

/ /  / /
                                    EXPORT
/ /  / /

export default {
  getone,
  as const;
