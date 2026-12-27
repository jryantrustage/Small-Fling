import type {
  LifeAppCreateRequest,
  LifeAppCreatePayload,
  LifeAppGetResponse,
  LifeAppUpdateResponse,
  LifeQuoteRequest,
  LifeQuotePayload,
  LifeStartEAppRequest,
  LifeStartEAppResponse,
  LifeHealthQuestionsRawPayload,
  LifeSubmitApplicationPayload,
} from '#src/entities/Life/types.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
import { generatePaymentDateOptions } from '#src/common/utils/date.utils.ts';
import path from 'node:path';
import { v4 as uuidv4 } from 'uuid';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //


const RESPONSE_DIR = path.join(
  import.meta.dirname,
  '../responses/life',
);

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

function generateQuote(_quoteRequest: LifeQuoteRequest): Promise<GeneralResponse<LifeQuotePayload>> {
  return MockRepo.readResponse(RESPONSE_DIR, 'lifeQuote.json');
}

function createApp(_appRequest: LifeAppCreateRequest): Promise<GeneralResponse<LifeAppCreatePayload>> {
  return MockRepo.readResponse<GeneralResponse<LifeAppCreatePayload>>(RESPONSE_DIR, 'lifeAppcreate.json').then((jsonResponse) => {
    const paymentDateOptions = generatePaymentDateOptions(3) as [{ date: string; billDay: number }];
    const billing = jsonResponse.payload.billing;
    if (billing) {
      billing.firstPaymentDateOptions = paymentDateOptions;
      billing.firstPaymentDateOptionsCreditCard = paymentDateOptions;
    }
    return MockRepo.replaceTokens(jsonResponse, ['{{externalAppId}}'], [uuidv4()]);
  });
}

function getApp(appId: string): Promise<LifeAppGetResponse> {
  return MockRepo.readResponse<LifeAppGetResponse>(RESPONSE_DIR, 'lifeApplication.json').then((jsonResponse) => {
    return MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]);
  });
}

function updateApp(appId: string): Promise<LifeAppUpdateResponse> {
  return MockRepo.readResponse<LifeAppUpdateResponse>(RESPONSE_DIR, 'lifeApplication.json').then((jsonResponse) => {
    return MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]);
  });
}

function startEApp(_startRequest: LifeStartEAppRequest): Promise<GeneralResponse<LifeStartEAppResponse>> {
  return MockRepo.readResponse(RESPONSE_DIR, 'lifesStartEApp.json');
}

function getHealthQuestionsRaw(_productCode: string, _state: string, _additionalCoverage?: boolean): Promise<GeneralResponse<LifeHealthQuestionsRawPayload>> {
  return MockRepo.readResponse(RESPONSE_DIR, 'lifeHealthQuestionsRaw.json');
}

function submitApplication(_appId: string): Promise<GeneralResponse<LifeSubmitApplicationPayload>> {
  return MockRepo.readResponse(RESPONSE_DIR, 'lifeSubmitApplication.json');
}

// ========================================================================= //
//                                  EXPORT                                   //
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
