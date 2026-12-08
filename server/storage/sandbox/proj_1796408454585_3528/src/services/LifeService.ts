import path from 'node:path';
import { v4 as uuidv4 } from 'uuid';

import { generatePaymentDateOptions } from '#src/common/utils/date.utils.ts';
import type {
    LifeAppCreatePayload,
    LifeAppCreateRequest,
    LifeAppGetResponse,
    LifeAppUpdateResponse,
    LifeHealthQuestionsRawPayload,
    LifeQuotePayload,
    LifeQuoteRequest,
    LifeStartEAppRequest,
    LifeStartEAppResponse,
    LifeSubmitApplicationPayload,
} from '#src/entities/Life/index.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/life');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

function generateQuote(
    _quoteRequest: LifeQuoteRequest,
): Promise<GeneralResponse<LifeQuotePayload>> {
    return MockRepo.readResponse<GeneralResponse<LifeQuotePayload>>(
        RESPONSE_DIR,
        'lifeQuote.json',
    );
}

function createApp(
    _appRequest: LifeAppCreateRequest,
): Promise<GeneralResponse<LifeAppCreatePayload>> {
    return MockRepo.readResponse<GeneralResponse<LifeAppCreatePayload>>(
        RESPONSE_DIR,
        'lifeAppCreate.json',
    ).then((jsonResponse) => {
        const paymentDateOptions = generatePaymentDateOptions(3);
        const billing = jsonResponse.payload.billing;
        if (billing) {
            billing.firstPaymentDateOptions = paymentDateOptions;
            billing.firstPaymentDateOptionsCreditCard = paymentDateOptions;
        }
        return MockRepo.replaceTokens(jsonResponse, ['{{externalAppId}}'], [uuidv4()]);
    });
}

function getApp(appId: string): Promise<LifeAppGetResponse> {
    return MockRepo.readResponse<LifeAppGetResponse>(
        RESPONSE_DIR,
        'lifeApplication.json',
    ).then((jsonResponse) => MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]));
}

function updateApp(appId: string): Promise<LifeAppUpdateResponse> {
    return MockRepo.readResponse<LifeAppUpdateResponse>(
        RESPONSE_DIR,
        'lifeApplication.json',
    ).then((jsonResponse) => MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]));
}

function startEApp(
    _startRequest: LifeStartEAppRequest,
): Promise<GeneralResponse<LifeStartEAppResponse>> {
    return MockRepo.readResponse<GeneralResponse<LifeStartEAppResponse>>(
        RESPONSE_DIR,
        'lifeStartEApp.json',
    );
}

function getHealthQuestionsRaw(
    _productCode: string,
    _state: string,
    _additionalCoverage?: boolean,
): Promise<GeneralResponse<LifeHealthQuestionsRawPayload>> {
    return MockRepo.readResponse<GeneralResponse<LifeHealthQuestionsRawPayload>>(
        RESPONSE_DIR,
        'lifeHealthQuestionsRaw.json',
    );
}

function submitApplication(
    _appId: string,
): Promise<GeneralResponse<LifeSubmitApplicationPayload>> {
    return MockRepo.readResponse<GeneralResponse<LifeSubmitApplicationPayload>>(
        RESPONSE_DIR,
        'lifeSubmitApplication.json',
    );
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    generateQuote,
    createApp,
    getApp,
    updateApp,
    startEApp,
    getHealthQuestionsRaw,
    submitApplication,
} as const;
