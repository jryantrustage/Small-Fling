import type { VoiceSessionMetadata } from './VoiceSessionMetadata.js';

interface UpdateVoiceSessionCallbackRequestData {
    providerCallId: string;
    signatureSessionId: number;
    metadata: VoiceSessionMetadata;
}

interface UpdateVoiceSessionCallbackRequest {
    specVersion: string;
    type: VoiceSessionEventType;
    source: string;
    subject: string;
    id: string;
    time: string;
    dataContentType: string;
    dataSchema: string;
    data: UpdateVoiceSessionCallbackRequestData;
}

export enum VoiceSessionEventType {
    SignedDocumentFilesAvailable = 'SignedDocumentFilesAvailable',
    VoiceRecordingFileAvailable = 'VoiceRecordingFileAvailable',
    DocumentSignaturesComplete = 'DocumentSignaturesComplete',
    SignatureSessionCanceled = 'SignatureSessionCanceled',
    VoiceRecordingStarted = 'VoiceRecordingStarted',
    VoiceRecordingComplete = 'VoiceRecordingComplete',
    SignatureSessionArchived = 'SignatureSessionArchived',
    VoiceRecordingCanceled = 'VoiceRecordingCanceled',
    SignatureSessionInvalidated = 'SignatureSessionInvalidated',
}

export type { UpdateVoiceSessionCallbackRequest ;
