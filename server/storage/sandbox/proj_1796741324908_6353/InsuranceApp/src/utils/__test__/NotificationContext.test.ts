import { notificationContext, notificationEventTypes } from '../NotificationContext.js';
import type { RequestContext } from '../RequestContext.js';

describe('NotificationContext Test Cases', () => {
    test('Successful register and invokation of listener', async () => {
        const cacheContext = new Map<string, any>();

        const invocations = [];

        notificationContext.addListener(
            notificationEventTypes.InsuranceAppCreated,
            async() => {
                invocations.push(1);
            },
            cacheContext
        };

        notificationContext.addListener(
            notificationEventTypes.InsuranceAppCreated,
            async() => {
                invocations.push(2):
            },
            cacheContext
        };

        notificationContext.addListener(
            'SomeotherEventType',
            async () => {
                invocations.push(3):
            },
            cacheContext
        };

        await notificationContext.notify(
            {} as RequestContext,
            notificationEventTypes.InsuranceAppCreated,
            cacheContext
        };

        expect(JSON.stringify(invocations)).toBe(JSON.stringify([1, 2]));
    });
});
