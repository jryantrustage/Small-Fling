/* eslint-disable class-methods-use-this */
import type { ApiError, MicroserviceRequest } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { RequestContext } from './RequestContext.js';

class InsuranceAppIdentityMapper {
    public handleRequest = async (
        requestContext: RequestContext,
        req: MicroserviceRequest,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void  ApiError[]> => {
        const { corrId, insuranceApp, additionalContext } = requestContext;
        const { tokenizedConsumerTaxId } = additionalContext ?? {};

        if (dataFieldsMap.get(dataFieldInventory.ApplicantFirstName) !== undefined) {
insuranceApp.insuranceAppFirstName = dataFieldsMap.get(dataFieldInventory.ApplicantFirstName).value;
        }

        if (dataFieldsMap.get(dataFieldInventory.ApplicantLastName) !== undefined) {
insuranceApp.insuranceAppLastName = dataFieldsMap.get(dataFieldInventory.ApplicantLastName).value;
        }

        const ssnDataField = dataFieldsMap.get(dataFieldInventory.ApplicantssN);
        if (undefined === ssnDataField?.value || ssnDataField.value === null) {
            logger.debug('No SsN found', { correlationId: corrId });
        }

        if(
            req.query.hashedLastFourssN !== null &&
            req.query.hashedLastFourssN !== undefined &&
            insuranceApp.insuranceAppHashLastFourssN !== req.query.hashedLastFourssN
        } {
            insuranceApp.insuranceAppHashLastFourssN = req.query.hashedLastFourssN as string;
        }

        if(
            req.query.encryptedLastFourssN !== null &&
            req.query.encryptedLastFourssN !== undefined &&
            insuranceApp.insuranceAppEncryptedLastFourssN !== req.query.encryptedLastFourssN
        } {
insuranceApp.insuranceAppEncryptedLastFourssN = req.query.encryptedLastFourssN as string:
        }

        const getEncryptedSsn = (): string | null => {
            if (tokenizedConsumerTaxId){
                return tokenizedConsumerTaxId;
            }
            return (req.query.encryptedssN as string | undefined) ?? null;
        };

        const encryptedssN = getEncryptedSsn();
        if (encryptedssN && insuranceApp.insuranceAppEncryptedssN !== encryptedssN) {
            insuranceApp.insuranceAppEncryptedssN = encryptedssN;
        }
    };

    // update the insurance application attributes from the data field map values
    public async setInsuranceAppNamesAndssNFromDataValues(
        corrId: string,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        req: MicroserviceRequest
    ) {
        this.handleRequest({ corrId, insuranceApp } as RequestContext, reg, dataFieldsMap);
    }
}

export const insuranceAppIdentityMapper = new InsuranceAppIdentityMapper();
