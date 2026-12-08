import path from 'node:path';
import * as MockRepo from '#src/repos/MockRepo.ts';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/health');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
// Get service information
function getInfo() {
    return MockRepo.readResponse(RESPONSE_DIR, 'info.json');
}
// Get health status
function getHealth() {
    return MockRepo.readResponse(RESPONSE_DIR, 'health.json');
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    getInfo,
    getHealth,
};
