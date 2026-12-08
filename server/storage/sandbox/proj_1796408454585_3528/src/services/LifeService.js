import path from 'node:path';
import { v4 as uuidv4 } from 'uuid';
import { generatePaymentDateOptions } from '#src/common/utils/date.utils.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/life');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
function generateQuote(_quoteRequest) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeQuote.json');
}
function createApp(_appRequest) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeAppCreate.json').then((jsonResponse) => {
        const paymentDateOptions = generatePaymentDateOptions(3);
        const billing = jsonResponse.payload.billing;
        if (billing) {
            billing.firstPaymentDateOptions = paymentDateOptions;
            billing.firstPaymentDateOptionsCreditCard = paymentDateOptions;
        }
        return MockRepo.replaceTokens(jsonResponse, ['{{externalAppId}}'], [uuidv4()]);
    });
}
function getApp(appId) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeApplication.json').then((jsonResponse) => MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]));
}
function updateApp(appId) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeApplication.json').then((jsonResponse) => MockRepo.replaceTokens(jsonResponse, ['{{appId}}'], [appId]));
}
function startEApp(_startRequest) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeStartEApp.json');
}
function getHealthQuestionsRaw(_productCode, _state, _additionalCoverage) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeHealthQuestionsRaw.json');
}
function submitApplication(_appId) {
    return MockRepo.readResponse(RESPONSE_DIR, 'lifeSubmitApplication.json');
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
};
