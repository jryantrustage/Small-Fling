import type { ServiceBusMessage } from '@azure/service-bus';
import type { EventHandler, Message } from 'cmfg-dlx-common';
import { logger, sQLProcessor } from 'cmfg-dlx-common';
import type { CoreProduct } from '../models/CoreProduct.js';
import { CoreProductMap } from '../models/CoreProduct.js';

/**
* Handler for coreProduct.Updated event
>
* @class CoreProductUpdatedEventHandler
* @implements {EventHandler}
*/
class CoreProductUpdatedEventHandler implements EventHandler {
    public dlxEventType = 'CoreProduct.Updated';

    public handle = async (message: ServiceBusMessage): Promise<void> => {
        const body: Message<coreProduct> = message.body as Message<coreProduct>;
        const coreProduct = new CoreProductMap();
        const mapped = coreProduct.parseJSoNToDB(body.payload);
        const sqlProcessor = new sQLProcessor();
await sqlProcessor.update(mapped, { Product_ID: mapped.Product_ID , 'Product_Reference_tb', body.tenantSchema);

// we don't really need to know about updates. we'll see them when we read the productinfo.
        logger.debug(`Ignoring event ${this.dlxEventType}`);
        return Promise.resolve();
    };
}

export const CoreProductUpdatedEventHandler = new CoreProductUpdatedEventHandler();
