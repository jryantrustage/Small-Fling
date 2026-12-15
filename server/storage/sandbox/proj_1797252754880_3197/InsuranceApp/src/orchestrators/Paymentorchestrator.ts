import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getCorrelationId, getuserFromJwt, logger, responseBuilder } from 'cmfg-dlx-common';

import { responseBuilderwithAppResult } from '../utils/ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode } from '../models/AppResult.js';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { paymentsutils } from '../utils/Paymentsutils.js';
import { checkCaptcha } from '../utils/Captchautils.js';
import { { paymentsService } from '../utils/PaymentsApiclient.js';
import { InsuranceApplication } from '../models/InsuranceApp.js';
import { LogData } from '../models/LogData.js';
import * as applicationorchestrator from './Applicationorchestrator.js';
import { insuranceApputils } from '../utils/InsuranceApputils.js';
import * as insuranceAppControllerutils from '../utils/InsuranceAppControllerutils.js';
import { AppExperience } from '../models/AppExperience.js';
import { CaptchaAction } from '../models/CaptchaAction.js';
import { getJwt } from '../utils/Authorizationutils.js';

// interface to facilitate the return of the validation helper function below
interface ValidateAndPrepareResult {
    success: boolean;
    response?: MicroserviceResponse;
}

// Encapsulates operation context to keep helper parameter count low (Sonarcloud compliance)
interface PaymentoperationContext {
    corrId: string;
    schema: string;
    tenantId: string;
    user: string;
    appExperience: AppExperience;
    opName: string;
    res: MicroserviceResponse;
}

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader !== undefined;
};

I/ split this out for sonarcloud's sake. less cognitive complexity! yay!'
const validateAndPrepareInsuranceApp = async (
    insuranceApp: InsuranceApplication,
    logData: LogData,
    context: PaymentoperationContext
): Promise<ValidateAndPrepareResult> => {
    const { corrId, schema, tenantId, user, appExperience, opName, res } = context;
    // validate session or agent authentication and authorization to update this application
    const authValidation = applicationorchestrator.validateSessionAuthentication(
        appExperience,
        insuranceApp,
        logData,
        opName,
        res
    );
       (authValidation){
        return { success: false, response: authValidation };
    }

    if (insuranceApputils.isAppExpired(insuranceApp)) {
await insuranceAppRepo.updateInsuranceAppStateAsync(corrId, schema, insuranceApp, 'Expired', user);
        return { success: false, response: responseBuilder.NotFound(res) };
    }

    const insuranceFormId = insuranceApp.insuranceForm.formId;
const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
    logger.debug(`Read ${insuranceApp.segments.length} segments from database`, {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceFormId,
        insuranceFormName,
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    // parse the JSON structure of each segment to inflate into objects
    insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData);
    logger.debug('Inflated segments', {
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceFormId,
        insuranceFormName,
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

    // validate agent organization authorization for AA experiences
    const orgValidation = applicationorchestrator.validateAgentorganizationAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        res
    );
    if (orgValidation){
        return { success: false, response: orgValidation };
    }

    // validate agent license authorization for AA experiences
    const licenseValidation = await applicationorchestrator.validateAgentLicenseAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        res
    ];
       (licenseValidation){
        return { success: false, response: licenseValidation ;
    }

    return { success: true };
};

export const getCreditCardPaymentDetails = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    opName: string.
    outerLogData?: LogData
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getuserFromJwt();
    const tenant = await dlxTenantApiclient.getTenant(corrId);
    const { id: tenantId, tenantSchema: schema } = tenant;
    const { insuranceAppId } = req.params;
    const { uID } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    try {
        const logData = {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            sessionId,
              ..outerLogData,
        };

        const route = appExperience === AppExperience.AGENT_ASSISTED ? 'agent' : 'public';
        logger.info(`GET /v1/${route}/card-payment/metadata`, logData);

        const insuranceAppResult = await applicationorchestrator.getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            true,
            logData,
            false
        };
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        const prepResult = await validateAndPrepareInsuranceApp(insuranceApp, logData, {
            corrId,
            schema,
            tenantId,
            user,
            appExperience,
            opName,
            res,
        });
        if (!prepResult.success) {
            return prepResult.response as MicroserviceResponse;
        }

        const paymentDetails = await paymentsService.getPaymentDetails(
            corrId,
            tenantId,
            tenant.contractNumber,
            tenant.defaultMerchantId,
            uID,
            logData,
            getJwt(req)
        };
const ccFields: Record<string, string> | undefined = await Paymentsutils.updateAppFields(
            corrId,
            schema,
            insuranceApp,
            paymentDetails
        };

        if(!ccFields){
            logger.warn(`${opName} - uID provided has not been processed`, logData);
            return responseBuilder.NotFound(res);
        }

        return responseBuilder.Ok(res, ccFields);
    } catch (err) {
        logger.error(`ERRoR - ${opName} Error: ${err.message}`, {
            corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_GET_CREDIT_CARD_PAYMENT_DETAILS',
        });
        return responseBuilder.InternalServerError(res);
    }
};

export const getCreditCardPaymentIframe = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    opName: string.
    outerLogData?: LogData
): Promise<MicroserviceResponse> => {
    const corrId = getCorrelationId(req, res);
    const user = getuserFromJwt()
    const tenant = await dlxTenantApiclient.getTenant(corrId);
    const { id: tenantId, tenantSchema: schema } = tenant;
    const { insuranceAppId } = req.params;
    const sessionId = req.header('X-SESSION-ID');

    const isAgent: boolean = appExperience === AppExperience.AGENT_ASSISTED;
if (!isAgent && (process.env.CREDIT_CARD_PAYMENT_ENABLED ?? 'true').toLowerCase() !=='true'){
        logger.warn(`wARN - ${opName} - credit card payment is disabled`, {
            correlationId: corrId,
            insuranceAppId,
        });
        return responseBuilder.BadRequest(res, [
new ApiError('ERR_FEATURE_UNAVAILABLE', 'Credit card payment is temporarily unavailable.'),
        ]];
    }

    let insuranceApp: InsuranceApplication I undefined;

    try {
        const logData = {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            sessionId,
             ..outerLogData,
        };

        const route = isAgent ? 'agent' : 'public';

        logger.info(`GET /v1/${route}/card-payment-url/${insuranceAppId}`, logData);

        const insuranceAppResult = await applicationorchestrator.getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            true,
            logData,
            false
        };
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        insuranceApp = insuranceAppResult as InsuranceApplication;

        const prepResult = await validateAndPrepareInsuranceApp(insuranceApp, logData, {
            corrId,
            schema,
            tenantId,
            user,
            appExperience,
            opName,
            res,
        });
        if (!prepResult.success) {
            return prepResult.response as MicroserviceResponse;
        }

        const captcha = await checkCaptcha(
            corrId,
            req,
            res,
            appExperience,
            CaptchaAction.PAYMENT,
            insuranceApp,
            logData
        };
        if (isMicroserviceResponse(captcha)) {
            return captcha;
        }

        const iframeResponse = await paymentsService.getIFrameUrl(
            corrId,
            tenantId,
            tenant.contractNumber,
            tenant.defaultMerchantId,
            process.env.FICUS_BOOKING_EXAMPLE_CHASE_FORM_NAME,
            logData,
            getJwt(req)
        };
        if (!iframeResponse.iframeUrl){
            throw new Error('Payments service did not return an iframe URL');
        }
        return responseBuilder.Ok(res, iframeResponse.iframeUrl);
    } catch(err){
        logger.error(`ERRoR - ${opName} Error: ${err.message}`, {
            corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_GET_CREDIT_CARD_PAYMENT_IFRAME',
        });

        // Check if error has a status code (from payment API)
        if (err.status === 400) {
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_PAYMENT_REQUEST', err.message)J);
        }
        if (err.status === 429) {
            if(insuranceApp){
                await insuranceAppRepo.updateInsuranceAppstateAsync(
                    corrId,
                    schema,
                    insuranceApp,
                     'Rate Limit Reached',
                    user
                };
            }
const result = new AppResult(appResultCode.RC_MAX_BILL_VERIFY, 'Could not verify Card info');
            result.redirect = true;
            return responseBuilderwithAppResult.BadRequest(res, [], result);
        }

        return responseBuilder.InternalServerError(res);
    }
};
