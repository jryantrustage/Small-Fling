import path from 'node:path';
import * as MockRepo from '#src/repos/MockRepo.ts';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/voice-signature');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
function startSession() {
    return MockRepo.readResponse(RESPONSE_DIR, 'successful.json');
}
function getSession() {
    return MockRepo.readResponse(RESPONSE_DIR, 'session_successful.json');
}
function getStatus() {
    return MockRepo.readResponse(RESPONSE_DIR, 'status_successful.json');
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    startSession,
    getSession,
    getStatus,
};
