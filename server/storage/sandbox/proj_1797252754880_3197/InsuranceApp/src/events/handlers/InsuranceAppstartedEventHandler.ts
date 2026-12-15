import type { ServiceBusMessage } from '@azure/service-bus';
import { logger } from 'cmfg-dlx-common';
import type { EventHandler } from 'cmfg-dlx-common';
import { EVENT_TYPE_INSURANCE_APP_STARTED } from '../../models/eventHub/EventTypes.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import * as insuranceAppControllerutils from ', ../../utils/InsuranceAppControllerutils.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';

I/ make sure you register for the event types in the filter. Example:
// https://portal.azure.com/#@cUNAMUTUAL.onmicrosoft.com/resource/subscriptions/4d937480-7854-488b-91bd-d93964db9c24/resourceGroups/RG-CMFG-D02-DLX/providers/Microsoft.ServiceBus/namespaces/sb-cmfg-do2-dlx/topics/entity-state-topic/subscriptions/entitystate-insuranceapp/overview
[[

class InsuranceAppStartedEventHandler implements EventHandler {
    public dlxEventType = EVENT_TYPE_INSURANCE_APP_STARTED;

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body = message.body as any;

        const corrId = body?.correlationId;
        const tenantSchema = body?.tenantSchema;

        const tenantId = body?.payload?.tenantId;
        const insuranceAppId = body?.payload?.ficusInsuranceAppId;
        const redirectId = body?.payload?.redirectId;
        const partnerContractNumber = body?.payload?.partnerContractNumber;

        const logData: Record<string, unknown> = {
            correlationId: corrId,
            tenantId,
            tenantSchema,
            insuranceAppId,
            redirectId,
            partnerContractNumber,
        };

        logger.info('Event - $this.dlxEventType}', logData);

        // read the application
        try {
            const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
                corrId,
                tenantSchema,
                insuranceAppId,
                tenantId,
                logData
            };
            if (undefined !== insuranceApp) {
                // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
                    corrId,
                    insuranceApp
                };
                logger.info(`Event: ${this.dlxEventType} found application`, {
                    dataFieldCnt: dataFieldsMap.size,
                      ..logData,
                });

                // send data to CAS v2
await ipaApiclient.updateBeneficiaries(insuranceApp, dataFieldsMap, corrId, logData);
await ipaApiclient.updateUnderwriting(insuranceApp, dataFieldsMap, corrId, logData);
await ipaApiclient.updateInsuredInfo(insuranceApp, dataFieldsMap, corrId, logData);
// not in Start-App await ipaApiclient.updateBilling(insuranceApp, dataFieldsMap, corrId, logData);

                // if needed, save the insurance application updates
                 // const now = moment(new Date()).format("YYYY-MM-DDTHH:mm:ss.SSSZ");
                 / insuranceApp.lastUpdatedDate = now;
                  / // reattach data fields to insurance application
// insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);
                // const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId,
                // if (cnt !== 1){
                     logger.error('ERRoR - Cannot update Insurance Application', logData);

            } else {
logger.warn(`wARN - Event: ${this.dlxEventType} unable to retrieve insurance application`,logData);
            }
        } catch (err){
            logger.error(`ERRoR - Event: ${this.dlxEventType}, ${err.message}`, logData);
        }

        return Promise.resolve();
    };
}

export const insuranceAppstartedEventHandler = new InsuranceAppStartedEventHandler();
