import path from 'node:path';

import type {
    SessionResponse,
    StartResponse,
    VoiceStatusResponse,
} from '#src/entities/VoiceSignature/index.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/voice-signature');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

function startSession(): Promise<GeneralResponse<StartResponse>> {
    return MockRepo.readResponse<GeneralResponse<StartResponse>>(
        RESPONSE_DIR,
        'successful.json',
    );
}

function getSession(): Promise<GeneralResponse<SessionResponse>> {
    return MockRepo.readResponse<GeneralResponse<SessionResponse>>(
        RESPONSE_DIR,
        'session_successful.json',
    );
}

function getStatus(): Promise<GeneralResponse<VoiceStatusResponse>> {
    return MockRepo.readResponse<GeneralResponse<VoiceStatusResponse>>(
        RESPONSE_DIR,
        'status_successful.json',
    );
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    startSession,
    getSession,
    getStatus,
} as const;
