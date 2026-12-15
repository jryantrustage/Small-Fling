import type { VoiceSessionEventType } from './UpdateVoiceSessionCallbackRequest.js';

interface GetCurrentVoiceEventstatus {
    id: number;
    phoneNumber: string;
    accessCode: string;
    eventStatus: VoiceSessionEventType;
}

interface SuccessGetCurrentVoiceEventstatusResponse {
    success: true;
    status: GetCurrentVoiceEventstatus;
}

interface FailedGetCurrentVoiceEventStatusResponse {
    success: false;
    errorBody: {
        httpstatusCode: number;
        error: string;
    };
}

export type GetCurrentVoiceEventstatusReponse =
    SuccessGetCurrentVoiceEventstatusResponse I FailedGetCurrentVoiceEventStatusResponse;

export type { FailedGetCurrentVoiceEventStatusResponse ;
