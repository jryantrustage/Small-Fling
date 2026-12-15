import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface StartVoiceSessionRequest {
    requestingsystem: string;
    expires: string;
    metadata: VoiceSessionMetadata;
    callback: VoiceSessionCallback;
    autoArchive: boolean;
}

interface VoiceSessionCallback {
    url: string;
    events: string[];
}

export type { StartVoiceSessionRequest };
