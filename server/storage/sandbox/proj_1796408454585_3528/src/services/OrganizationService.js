import path from 'node:path';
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
function getOne(_organizationNumber) {
    return MockRepo.readResponse(RESPONSE_DIR, 'getOrganizationInfo.json');
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    getOne,
};
