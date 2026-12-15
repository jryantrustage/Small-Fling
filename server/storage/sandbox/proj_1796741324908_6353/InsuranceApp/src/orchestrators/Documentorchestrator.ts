import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { LogData } from '../models/LogData.js';
import * as applicationorchestrator from './Applicationorchestrator.js';
import * as insuranceAppControllerutils from '../utils/InsuranceAppControllerutils.js';
import { AppExperience } from '../models/AppExperience.js';

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
* experiences to read the contents of a document attached to an insurance
* application. AA applications will NoT have a session token generated for them
* and can only be read by agents from the same organization (checked via
   partner contract number in application data fields), while DTc applications
   require a session token that must match the one stored on the application
* record.
   @param res The response object we are using for the express Js response.
  @param appExperience Either "DTc" or "AA" for Web (Online) or Agent Assisted, respectively.
  @param opName The operation name, for logging purposes.
@param logData The additional data we want to log. Contains correlation ID, appID, tenantID,and the schema (TTRUSTAGE).
@returns An Internal Server Error if something went wrong while reading the document contents, a 404 if the document was not found, or a 20oo otherwise.
*/
export const readDocumentContents = async (
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const appId = logData.insuranceAppId as string;
    const schema = logData.schema as string;

const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(corrId, schema,appId, tenantId, logData);

    if (!insuranceApp){
        logger.warn(`wARN - ${opName} - insurance app not found`, logData);
        return responseBuilder.NotFound(res);
    }

    // validate session or agent authentication and authorization to access this application
    const authValidation = applicationorchestrator.validateSessionAuthentication(
        appExperience,
        insuranceApp,
        logData,
        opName,
        res
    );
       (authValidation){
        return authValidation;
    }

    // build a map of the existing insurance application data fields
    const dataFieldsMap =

    // validate agent organization authorization for AA experiences
    const orgValidation = applicationorchestrator.validateAgentorganizationAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        res
    );
    if (orgValidation){
        return orgValidation;
    }

    // validate agent license authorization for AA experiences
    const licenseValidation = await applicationorchestrator.validateAgentLicenseAuthorization(
        appExperience,
        dataFieldsMap,
        logData,
        opName,
        res
    );
    if (licenseValidation) {
        return licenseValidation;
    }

    try {
const stream = await ipaApiclient.getDocumentContents(corrId, insuranceApp, logData.documentId as string);

        if(!stream){
            return responseBuilder.NotFound(res);
        }

        return stream.pipe(res).status(200);
    } catch(error){
logger.error(`ERRoR - ${opName} - Error fetching file: ${error.message}`, { error, ...logData });
        return responseBuilder.InternalServerError(res);
    }
};
