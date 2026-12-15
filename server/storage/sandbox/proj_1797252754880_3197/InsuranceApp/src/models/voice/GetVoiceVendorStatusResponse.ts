interface GetVoiceVendorStatusResponse {
    name: string;
    description?: string;
    status: string;
    components: SubComponent[];
}

interface SubComponent {
    name: string;
    description?: string;
    status: string;
}

interface HealthyVoiceVendorStatusResponse
    healthy: true;
    body: GetVoiceVendorStatusResponse;
}

interface UnhealthyVoiceVendorStatusResponse {
    healthy: false;
    body: unknown;
}

export type VoiceVendorStatusReturn = HealthyVoiceVendorStatusResponse l UnhealthyVoiceVendorStatusResponse;

export type { GetVoiceVendorStatusResponse ;
