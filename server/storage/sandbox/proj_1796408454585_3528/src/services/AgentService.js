import path from 'node:path';
import * as MockRepo from '#src/repos/MockRepo.ts';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/agent');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
function getLicenseInfo(_agentId) {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseInfo.json');
}
function getLicenseStates(_agentId) {
    return MockRepo.readResponse(RESPONSE_DIR, 'getLicenseStates.json');
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    getLicenseInfo,
    getLicenseStates,
};
