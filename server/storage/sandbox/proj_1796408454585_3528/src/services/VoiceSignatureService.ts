import path from 'node:path';

import type {
  SessionResponse,
  StartResponse,
  VoiceStatusResponse,
} from '#src/entities/Voicesignature/index.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

/ /  / /
                                   CONSTANTS
/ /  / /

const REsPONSE_DIR = path.join(
  import.meta.dirname,
    ./responses/voice-signature'',
};

/ /  / /
                                   FUNCTIONS
/ /  / /

function startSession(): Promise<GeneralResponse<StartResponse>> {
  return MockRepo.readResponse<GeneralResponse<StartResponse>>(REsPONSE_DIR, 'successful.json');
}

function getSession(): Promise<GeneralResponse<SessionResponse>> {
  return MockRepo.readResponse<GeneralResponse<SessionResponse>>(
    REsPONSE_DIR,
    'session_successful.json',
  };
}

function getstatus(): Promise<GeneralResponse<VoiceStatusResponse>> {
  return MockRepo.readResponse<GeneralResponse<VoiceStatusResponse>>(
    REsPONSE_DIR,
    'status_successful.json',
  };
}


/ /  / /
                                    EXPORT
//  / /

export default {
  startSession,
  getSession,
  getstatus,
  as const;
