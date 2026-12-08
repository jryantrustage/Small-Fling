import path from 'node:path';

import type { InfoResponse } from '#src/entities/Health/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/health');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

// Get service information
function getInfo(): Promise<InfoResponse> {
    return MockRepo.readResponse<InfoResponse>(RESPONSE_DIR, 'info.json');
}

// Get health status
function getHealth(): Promise<string> {
    return MockRepo.readResponse<string>(RESPONSE_DIR, 'health.json');
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    getInfo,
    getHealth,
} as const;
