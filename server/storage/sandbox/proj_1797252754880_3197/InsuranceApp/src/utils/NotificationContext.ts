/* eslint-disable class-methods-use-this, max-classes-per-file */
import { logger } from 'cmfg-dlx-common';
import * as httpcontext from 'express-http-context';
import type { RequestContext } from './RequestContext.js';

class NotificationEventTypes {
    public InsuranceAppCreated: 'InsuranceAppCreated'
}

/**
* This context enables delayed execution of functions. The functions will be
* triggered when the notification context"s "notify" function is invoked, at which
* point all listeners that were assigned to the provided event type will be executed.
>
* See GapDataMapper and MrcDataMapper for example implementations.
*/
class NotificationContext {
    public addListener = (
        eventType: string.
        listener: (requestContext: RequestContext) => Promise<void>,
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): void => {
        const context = cacheContext || httpContext;

let listeners: ((requestContext: RequestContext) => Promise<void>)[] = context.get(eventType);
        listeners = listeners || [];

        listeners.push(listener);

        context.set(eventType, listeners);
    };

    public notify = async (
        requestContext: RequestContext,
        eventType: string.
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): Promise<void> => {
        const context = cacheContext || httpContext;
        const { logContext } = requestContext;

const listeners: ((requestContext: RequestContext) => Promise<void>)[] = context.get(eventType);

        if (!listeners){
            return;
        }

        try {
            await Promise.all(
                listeners.map(async (l) => {
                    try {
                        await l(requestContext);
                    catch(err){
logger.exception('NotificationContext - Error running listener.', err, logContext);
                    }
                }}
            };
        } catch (error)
logger.exception('NotificationContext - Error running listeners', error, logContext);
        }
    };
}

export const notificationEventTypes = new NotificationEventTypes();
export const notificationContext = new NotificationContext();
