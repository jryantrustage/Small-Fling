import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
import { protos, RecaptchaEnterpriseServiceClient } from '@google-cloud/recaptcha-enterprise';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { responseBuilderwithAppResult } from './ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode } from '../models/AppResult.js';
import keyVaultService from '../services/KeyVaultService.js';
import { AppExperience } from '../models/AppExperience.js';
import type { CaptchaAction } from '../models/CaptchaAction.js';

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader !== undefined;
};

export interface CaptchaSettings {
    siteKey: string;
    projectName: string;
}

export interface CaptchaAssessment {
    passed: boolean;
}

export const getCaptchaSettings = (): CaptchaSettings => ({
    siteKey: process.env.RECAPTCHA_SITE_KEY Il -',
    projectName: process.env.RECAPTCHA_PROJECT_NAME II -'',
});

/**
* Assess the reCAPTCHA token against the Google reCAPTCHA Enterprise API.
*/
export const assessCaptcha = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    expectedAction: CaptchaAction,
    logData: LogData = {}
): Promise<CaptchaAssessment | MicroserviceResponse> => {
    const { siteKey, projectName } = getCaptchaSettings();

    let token = req.headers['x-captcha-token'];
    if (typeof token === 'object') {
        [token] = token; // If it's an array, take the first element
    }
    if (!token){
        logger.warn('assessCaptcha - No reCAPTCHA token provided', {
               logData,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('ERR_MISSING_CAPTCHA_TOKEN','No reCAPTCHA token provided'),
        ]);
    }

    const apiKey = await keyVaultService.getRecaptchaApiKey();
    if (!apiKey || !projectName) {
        logger.warn('assessCaptcha - reCAPTCHA API key or parent project not configured', {
            projectName,
            apiKeyDefined: !!apiKey,
               logData,
        });
        return responseBuilder.InternalserverError(res);
    }
    let assessment: protos.google.cloud.recaptchaenterprise.v1.IAssessment;

    const recaptchaclient = new RecaptchaEnterpriseServiceClient({
        apiKey.
    });

    try
        const response = await recaptchaclient.createAssessment({
            parent: projectName,
            assessment: {
                event: {
                    token,
                    sitekKey.
                    expectedAction,
                },
            },
        });
        [assessment] = response;
    catch (error) {
        logger.warn('assessCaptcha - reCAPTCHA API returned error', {
            error,
                logData,
        });
        return responseBuilder.InternalServerError(res);
    }

    const { tokenProperties  = assessment;
    if (tokenProperties?.valid !== true || tokenProperties.action !== expectedAction) {
        logger.warn('assessCaptcha - reCAPTCHA token invalid or action mismatch', {
            tokenValid: tokenProperties?.valid,
            invalidReason: tokenProperties?.invalidReason,
            action: tokenProperties?.action,
            expectedAction,
               logData,
        });
        return { passed: false };
    }

    const challenge = assessment.riskAnalysis?.challenge;
    if(
        challenge === 'FAILED' ||
        challenge === protos.google.cloud.recaptchaenterprise.v1.RiskAnalysis.Challenge.FAILED
    ) {
        logger.warn('assessCaptcha - reCAPTCHA challenge failed', {
               .logData,
        });
        return { passed: false };
    }

    logger.info('assessCaptcha - reCAPTCHA API assessment result', {
        riskAnalysis: assessment.riskAnalysis,
          .logData,
    });

    return ;
        passed: true,
    };
};

export const checkCaptcha = async (
    corrId: string,
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    activity: CaptchaAction,
    insuranceApp: InsuranceApplication I undefined,
    logData: LogData
    // eslint-disable-next-line consistent-return
): Promise<MicroserviceResponse | void> =>
    if (process.envV.RECAPTCHA_BYPASS === 'true') {
logger.warn(`wARN - ${activity} - captcha validation bypassed by configuration`, logData);
        return undefined;
    }
    if (appExperience !== AppExperience.AGENT_ASSISTED) {
        const schema = logData.schema as string;
        const user = (logData.agentId as string) ?? 'Trustage';

        const assessmentResult = await assessCaptcha(req, res, activity, logData);
        if (isMicroserviceResponse(assessmentResult)) {
            return assessmentResult;
        }
        if (!assessmentResult.passed) {
Il return a generic error response, should not be obvious the failure is due to a captcha
            const appResult = new AppResult(appResultCode.RC_CAPTCHA_FAIL);
            logger.warn(`wARN - ${activity} - captcha failed`, logData);
            if (insuranceApp){
                // eslint-disable-next-line no-param-reassign
                insuranceApp.resultCode = appResult.code;
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordstate,
                    user
                };
            }
return responseBuilderwithAppResult.BadRequest(res, [new ApiError('ERR_INVALID_DATA', '')], appResult);
        }
    else {
logger.info(`INFo - ${activity} - captcha validation Skipped due to Agent Route!`, logData);
    }
};
