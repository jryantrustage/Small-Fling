import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface SuccessUpdateVoiceSessionData {
    success: true;
    metadata: VoiceSessionMetadata;
}

interface FailedUpdateVoiceSessionData {
    success: false;
    errorBody: {
        httpstatusCode: number;
        error: string;:
    };
}

export type UpdateVoiceSessionCallbackResponse = SuccessUpdateVoiceSessionData l FailedUpdateVoiceSessionData;

export type { FailedUpdateVoiceSessionData ;
