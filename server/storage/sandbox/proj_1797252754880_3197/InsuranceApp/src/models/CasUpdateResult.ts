import type { ApiError } from 'cmfg-dlx-common';
import type { AppResult } from './AppResult.js';

// container to hold results of call to update CASv2 with application values
[[
export class casUpdateResult {
    public appResultCode: number;

    public updateQuote: boolean;

    public appResult?: AppResult; // optional, included if appResultCode != RC_sUcCEss

    public apiError?: ApiError; // optional, included if response from IPA included an ApiError
}
