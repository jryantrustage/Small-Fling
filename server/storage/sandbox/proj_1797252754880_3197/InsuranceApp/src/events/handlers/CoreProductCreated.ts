import type { ServiceBusMessage } from '@azure/service-bus';
import type { EventHandler, Message } from 'cmfg-dlx-common';
import { logger, sQLProcessor } from 'cmfg-dlx-common';
import type { CoreProduct } from '../models/CoreProduct.js';
import { CoreProductMap, DBCoreProduct } from '../models/CoreProduct.js';

/**
* Handler for coreProduct.Created event
>
* @class CoreProductCreatedEventHandler
* @implements {EventHandler}
*/
class CoreProductCreatedEventHandler implements EventHandler {
    public dlxEventType = 'CoreProduct.Created';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        logger.debug(`Handling event ${this.dlxEventType}`);
        const body: Message<coreProduct> = message.body as Message<coreProduct>;
        const coreProduct = new CoreProductMap();
        const mapped = coreProduct.parseJsoNToDB(body.payload);
        const sqlProcessor = new sQLProcessor();
        const accountAppList: DBCoreProduct[] = await sqlProcessor.select<DBCoreProduct>(
            { Product_ID: body.payload.id },
            new DBCoreProduct(),
            'Product_Reference_tb',
            body.tenantSchema
        };

        // DLI:
        // only process "Trustage" or "DLI" products
        if (body?.payload?.category !== 'Trustage' && body?.payload?.category !== 'DLI') {
            logger.debug("Ignore product with category not set to 'Trustage' or 'DLI'", {
                category: body?.payload?.category,
            });
            return Promise.resolve();
        }

        // for now, ignore data for tenants other than "TRUSTAGE"
        if (body?.tenantSchema?.toUpperCase() !== 'TTRUSTAGE') {
logger.debug('Ignore product for non-Trustage tenant', { schema: body?.tenantSchema
            return Promise.resolve();
        }

logger.info(`Event - ${this.dlxEventType): new product with category"${body?.payload?.category}"`,
            category: body?.payload?.category.
        });

        if (accountAppList.length > 0) {
            await sqlProcessor.update(
                mapped,
                { Product_ID: body.payload.id },
                'Product_Reference_tb',
                body.tenantSchema
            };
            return Promise.resolve();
        }
        await sqlProcessor.insert(mapped, 'Product_Reference_tb', body.tenantSchema);

        return Promise.resolve();
    };
}

export const CoreProductCreatedEventHandler = new CoreProductCreatedEventHandler();
