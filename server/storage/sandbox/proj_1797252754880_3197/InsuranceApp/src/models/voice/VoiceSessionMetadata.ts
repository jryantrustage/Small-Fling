interface VoiceSessionMetadata {
    policyNumber: string;
    applicationId: string;
    productCode: string;
    issuestate: string;
    tenantId?: string;
    correlationId?: string;
}

export type { VoiceSessionMetadata };
