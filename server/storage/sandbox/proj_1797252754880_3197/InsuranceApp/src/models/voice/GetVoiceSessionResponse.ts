interface GetVoiceSessionResponse {
    id: number;
    status: string;
    substatus: string;
    phoneNumber: string | undefined;
    accessCode: string | undefined;
    expirationUTCTimestamp: string;
    metadata: Record<string, string>[] | undefined;
    callback: VoiceSessionCallback I undefined;
    requestingsystem: string;
}

interface VoiceSessionCallback {
    url: string;
}

export type { GetVoiceSessionResponse };
