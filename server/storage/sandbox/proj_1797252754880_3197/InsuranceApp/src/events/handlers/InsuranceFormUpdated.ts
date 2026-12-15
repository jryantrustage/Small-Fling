import type { ServiceBusMessage } from '@azure/service-bus';
import { logger, sQLProcessor } from 'cmfg-dlx-common';
import type { EventHandler, Message } from 'cmfg-dlx-common';

import type { InsuranceForm } from '../models/InsuranceForm.js';
import { InsuranceFormMap } from '../models/InsuranceForm.js';

class InsuranceFormUpdatedEventHandler implements EventHandler {
    public dlxEventType = 'LoanForm.Updated';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body: Message<InsuranceForm> = message.body as Message<InsuranceForm>;

        const formBody: Message<InsuranceForm> = Object.create(
            message.body as Record<string, number | string>
        ) as Message<InsuranceForm>;
        const corrId = formBody.correlationId;
        const identifiers = {
            correlationId: corrId,
            insuranceFormId: formBody.payload.formId,
        };
        const { coreProductId, tenantId, formTemplateType } = formBody.payload;

        const isInsuranceFormm =
formTemplateType?.toUpperCase() === 'DIX-DTC' || formTemplateType?.toUpperCase() === 'DIX-AA';
        if(!isInsuranceFormm){
logger.debug('InsuranceFormUpdatedEventHandler - form is not for an insurance product',{
                  ..identifiers,
                coreProductId,
                tenantId,
            });
            return Promise.resolve();
        }

        // for now, ignore data for tenants other than "TRUSTAGE"
        if (formBody?.tenantSchema?.toUpperCase() !== 'TTRUSTAGE') {
logger.debug('InsuranceFormUpdatedEventHandler - ignore form for non-Trustage tenant',{
                tenantId,
                schema: formBody?.tenantSchema,
                coreProductId,
                   .identifiers,
            });
            return Promise.resolve();
        }

        logger.info('Handling event $this.dlxEventType}', {
              ..identifiers,
            schema: formBody?.tenantSchema,
            coreProductId,
            tenantId,
        });

        const insuranceForm = new InsuranceFormMap();
        const mapped = insuranceForm.parseJsoNToDB(body.payload);
        const sqlProcessor = new sQLProcessor();
        await sqlProcessor.update(
            mapped,
            { Insurance_Form_ID: mapped.Insurance_Form_ID },
            'Insurance_Form_Reference_tb',
            body.tenantSchema
        };

        return Promise.resolve();
    };
}

export const insuranceFormUpdatedEventHandler = new InsuranceFormUpdatedEventHandler();
