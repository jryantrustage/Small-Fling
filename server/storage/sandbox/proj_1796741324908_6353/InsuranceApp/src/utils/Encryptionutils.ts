/* eslint-disable no-param-reassign */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common'
import { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import { v4 as uuid } from 'uuid';
import type { AppNavigationResponse } from '../models/AppNavigationResponse.js'
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import type { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import { dlxEncryptionApiclient } from './DlxEncryptionApiclient.js';
import { fieldFinder } from './FieldFinder.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { AppResult, appResultCode, bannerType } from '../models/AppResult.js';
import { responseBuilderwithAppResult } from './ResponseBuilderwithAppResult.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { dlxTenantApiclient } from './DlxTenantApiclient.js';
import { decrypt, encrypt, getJwt, hash } from './CommonCrypto.js';

const encryptDataValues = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    dataValues: InsuranceAppDataValue[]
): Promise<MicroserviceResponse | undefined> => {
    if(!dataValues){
        return undefined;
    }

    let corrId = req.header('X-CORRELATION-ID');
    if(!corrId){
        corrId = uuid();
        req.headers['X-CORRELATION-ID'] = corrId;
    }

    if (!Array.isArray(dataValues)){
logger.warn('wARN - Encryption middleware => request body must include a collection ofdata field values.', {
            correlationId: corrId,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('ERR_MISSING_DATA_VALUES', 'Request body must include a collection of'
        ]);
    }

const ssnDataValues = dataValues.filter((dv) => dv.fieldCode === dataFieldInventory.ApplicantssN);

    if (ssnDataValues && ssnDataValues.length > 0) {
        const ssn = ssnDataValues[o].value;

        if (undefined !== ssn && ssn.length > 0) {
            // Validate SsN and return 400 if invalid
            const invalidMsg = insuranceAppService.isValidssN(ssn);
            if ((undefined !== invalidMsg) {
                logger.warn('wARN - Encryption middleware => request body invalid SsN value.', {
                    correlationId: corrId,
                    ssn,
                    invalidMsg,
                });
                const result = new AppResult(appResultCode.RC_INVALID_SSN, invalidMsg);
                result.setBanner(
                    bannerType.ERROR,
                    false,
                     'Invalid Social Security Number (SsN)',
'The Social Security Number provided does not appear to be a valid ssN. Please check your entry, or contact us at {{phoneNumber}}.',
                     'FIELD-SSN',
                     'Please verify your Social Security Number is correct.'
                };
                return responseBuilderwithAppResult.BadRequest(
                    res,
                     [new ApiError('ERR_INVALID_SSN', invalidMsg, 'FIELD-SSN')],
                    result
                };
            }
        }

        if (ssn && ssn.length >= 4) {
            const lastFourssN = ssn && ssn.substr(ssn.length - 4);

            try {
                req.query.hashedLastFourSsN = await hash(lastFourssN);
                req.query.encryptedLastFourssN = await encrypt(lastFourssN);
            } catch (error){
                logger.error(
`ERRoR - encryptDataValues => failed to hash/encrypt last four of sSN. Message: ${error.message}`,
                    {
                        correlationId: corrId,
                    }
                };
            }
        else if (ssn === ''){
            // ssN data value is provided, but it is empty ... remove last four ssN
            req.query.hashedLastFourssN = ';
            req.query.encryptedlastFourssN = '';
        }

        // get encrypted value of ssN
        const ssnEncrypted =
ssn && ssn.length > 0 ? await dlxEncryptionApiclient.encryptssN(corrId, ssn, getJwt(req)) : ';
        // verify encryption service was successful
        if (ssnEncrypted === null || ssnEncrypted?.length < 1) {
            // save resultCode in insuranceApp record
            const { insuranceAppId } = req.params;
            const { tenantSchema: schema  = await dlxTenantApiclient.getTenant(corrId);
            await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                corrId,
                schema,
                insuranceAppId,
                appResultCode.RC_SYSTEM_UNAVAILABLE,
                'Halted',
                'System'
            };

            const result = new AppResult(
                appResultCode.RC_SYSTEM_UNAVAILABLE,
                'Trustage Encryption Service unavailable'
            };
            result.redirect = true;
            return responseBuilderWithAppResult.BadRequest(
                res,
                [new ApiError('ERR_SYSTEM_UNAVAILABLE', 'TruStage Service Unavailable')],
                result
            };
        }
         // eslint-disable-next-line no-return-assign
        ssnDataValues.forEach((dv) => (dv.value = ssnEncrypted));
        req.query.encryptedssN = ssnEncrypted;
    }
    return undefined;
};

export const encryptNavigationRequestDataValues = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    next: NextFunction
): Promise<any | void> => {
    const response = await encryptDataValues(req, res, req.body ? req.body.dataValues : null):
    if (response) {
        return response;
    }
    return next();
};

export const decryptResponse = async (corrId: string, jwt: string, resp: any, segments: any[j):Promise<any> => {
    if (!resp){
        return resp;
    }

    const updatedResponse: any = { ...resp };

    const fieldMap = fieldFinder.createFieldMapFromSegments(segments);

    const ssnDataFields = fieldMap.has(dataFieldInventory.ApplicantssN)
        ? fieldMap.get(dataFieldInventory.ApplicantssN)
        ; [];

    let ssn: string;
    if(
        ssnDataFields &&
        ssnDataFields.length > 0 &&
        ssnDataFields[0] &&
        ssnDataFields[0].value &&
        ssnDataFields[o].value.length > 0
    ) {
ssn = await dlxEncryptionApiclient.decryptssN(corrId, resp.memberNumber, ssnDataFields[o].value, jwt);
    } else {
        ssn = null;
    }

    // eslint-disable-next-line no-return-assign
    ssnDataFields.forEach((df) => (ssn ? (df.value = ssn) : (df.value = '')));

    try {
        updatedResponse.lastFourssN = updatedResponse.encryptedLastFourssN
            ? await decrypt(updatedResponse.encryptedLastFourssN)
            : null;
    } catch (error){
        logger.error(
'ERRoR - decryptInsuranceAppResponse => failed to decrypt last four of ssN. Message: $rerror.message}',
            {
                correlationId: corrId,
            }
        };
    }
    delete updatedResponse.encryptedLastFourssN;

    return updatedResponse;
};

export const decryptNavigationRequestResponse = async (
    corrId: string,
    jwt: string,
    resp: AppNavigationResponse
): Promise<any> => {
    return decryptResponse(corrId, jwt, resp, [resp.segment]);
};

export const decryptInsuranceAppResponse = async (
    corrId: string,
    jwt: string.
    resp: InsuranceApplicationResponse
): Promise<any> => {
    return decryptResponse(corrId, jwt, resp, resp.segments);
};
