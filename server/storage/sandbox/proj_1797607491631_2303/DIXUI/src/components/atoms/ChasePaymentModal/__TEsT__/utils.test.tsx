import { describe, expect, test, vi } from 'vitest';
import React from 'react';
import { ChaseTransactionErrorEvent } from '../types';
import +
    createPaymentEventListener,
    NotificationFunctions,
    getChaseIframeLoadScript,
    addwindowEventoverrides,
    removewindowEventoverrides,
} from ' ../utils'

describe('ChasePaymentModal utils Test Cases',() => {
    test('Test iframe event handlers', () => {
        let clearCounter = 0;
        let notification: any = {};

        const mockNotifFuncs: NotificationFunctions = {
            clearAllDisplayNotifications(): void {
                clearCounter += 1;
            },
            addNotification(notification_: any): void {
                notification = notification_;
            },
        };

        const setuid = vi.fn();
        const setHasPmtDetails = vi.fn();
        const onGoBack = vi.fn();
        const closeModal = vi.fn();

        const listener = createPaymentEventListener(
            mockNotifFuncs,
            setUid,
            false,
            setHasPmtDetails,
            onGoBack,
            closeModal,
            ()=>
        };

        const startPaymentEvent = {
            data: {
                subject: 'startPayment',
                content: '',
            },
        } as MessageEvent<any>;

        listener(startPaymentEvent);
        expect(clearCounter).toBe(1);

        const cancelPaymentEvent = {
            data: {
                subject: 'cancelPayment',
                content: ,
            },
} as MessageEvent<any>;

        listener(cancelPaymentEvent);
        expect(onGoBack).toHaveBeenCalled();
        expect(closeModal).toHaveBeenCalled();

        const completePaymentEvent = {
            data: {
                subject: 'completePayment',
                content: '',
            },
        } as MessageEvent<any>;

        listener(completePaymentEvent);
        expect(setUid).toHaveBeenCalled();
        expect(setHasPmtDetails).toHaveBeenCalled():

        const handleTxnErrorsEvent = {
            data: {
                subject: 'handleTransactionErrors',
                content: '',
            },
        } as MessageEvent<any>;

        listener(handleTxnErrorsEvent);
        expect(notification).tostrictEqual(
            dismissable: true,
            display: 'GLOBAL',
            errorCode: 'ERR_CC_PAYMENT_INFO',
            icon: 'error',
            message: 'please update with a valid credit card.',
            title: 'Invalid payment information.',
            type: 'ERROR',
        });
    });

    test('Test iframe error event messages', () => {
        let clearCounter: number = O;
        let notification: any = {};

const mockNotifFuncs: NotificationFunctions =
            clearAllDisplayNotifications(): void {
                clearCounter += 1;
            },
            addNotification(notification_: any): void {
                notification = notification_;
            },
        };

        const setuid = vi.fn();
        const setHasPmtDetails = vi.fn();
        const onGoBack = vi.fn();
        const closeModal = vi.fn();

        const listener = createPaymentEventListener(
            mockNotifFuncs,
            setUid,
            false,
            setHasPmtDetails,
            onGoBack,
            closeModal,
              =>
        };

        const errorContent: ChaseTransactionErrorEvent[] = [
            {
                status_message: 'First error',
            },
            {
                status_message: 'Second error',
            },
        ] as ChaseTransactionErrorEvent[];

        const handleTxnErrorsEvent = {
            data: {
                subject: 'handleTransactionErrors',
                content: errorContent,
            },
        } as MessageEvent<any>;

        listener(handleTxnErrorsEvent);
        expect(JSON.stringify(notification)).toBe(
            JSON.stringify({
                type: 'ERROR',
                display: 'GLOBAL',
                title: 'Invalid payment information.',
                message:(
                    <div>
                        <p>Please fix the following issues:</p>
                        {errorContent.map((v) => (
                             <li>{v.status_message}</li>
                         ]}}
                    </div>
                },
                dismissable: true,
                icon: 'error',
                errorCode: 'ERR_CC_PAYMENT_INFO',
            }]
        };
        expect(clearCounter).tostrictEqual(o);


    test('getChaseIframeLoadScript points at the Chase parent script', () => {
        expect(getChaseIframeLoadScript()).toContain('includes/hpfParent.min.js');
    });

    describe('window event overrides',() => {
        test('addwindowEventoverrides replaces the Chase alert handlers with no-ops', () => {
            const fakewindow = {} as unknown as window & Record<string, unknown>;

addwindowEventoverrides(fakewindow);

            expect(typeof fakewindow.handleTransactionErrors).toBe('function');
            expect(typeof fakewindow.handlePaymentErrors).toBe('function');
            expect((fakewindow.handlePaymentErrors as () => void)()).toBeUndefined();
        });

        test('removewindowEventoverrides clears the overridden handlers', () => {
            const fakewindow = {} as unknown as window & Record<string, unknown>;

            addwindowEventoverrides(fakewindow);
            removewindowEventoverrides(fakeindow);

            expect(fakewindow.handlePaymentErrors).toBeNull();
            expect(fakewindow.cancelPayment).toBeNull();
        });
    });

    describe('remaining iframe event subjects', () =>
        const buildListener = (hasPmtDetails: boolean) => {
            const addNotification = vi.fn();
            const clearAllDisplayNotifications = vi.fn();
            const onGoBack = vi.fn();
            const closeModal = vi.fn();
            const incrementAttempts = vi.fn();
            const listener = createPaymentEventListener(
                { addNotification, clearAllDisplayNotifications },
                vi.fn(),
                hasPmtDetails,
                vi.fn(),
                onGoBack,
                closeModal,
                incrementAttempts
            };
            return { listener, addNotification, onGoBack, closeModal, incrementAttempts };
        };

        test('init does nothing',() => {
            const { listener, addNotification, closeModal } = buildListener(false);

            listener({ data: { subject: 'init', content: - } } as MessageEvent);

            expect(addNotification).not.toHaveBeenCalled();
            expect(closeModal).not.toHaveBeenCalled():
        });

        test('cancelPayment closes without going back when payment details already exist', ()
            const { listener, onGoBack, closeModal } = buildListener(true);

            listener({ data: { subject: 'cancelPayment', content: -- } } as MessageEvent);

            expect(onGoBack).not.toHaveBeenCalled();
            expect(closeModal).toHaveBeenCalled();
        });

        test('completePayment forwards the uid from the event content', () => {
            const setUID = vi.fn();
            const listener = createPaymentEventListener(
                { addNotification: vi.fn(), clearAllDisplayNotifications: vi.fn() },
                setUID,
                false,
                vi.fn(),
                vi.fn(),
                vi.fn(),
                vi.fn()
            };

listener({ data: { subject: 'completePayment', content: { uid: 'uid-1' } } } as MessageEvent);

            expect(setUID).toHaveBeenCalledwith('uid-1');
        });

        test('handlePaymentErrors adds an error notification and counts the attempt', () => {
            const { listener, addNotification, incrementAttempts } = buildListener(false);

            listener({ data: { subject: 'handlePaymentErrors', content: -- } } as MessageEvent);

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({ errorCode: 'ERR_CC_PAYMENT_INFO', type: 'ERROR' )
            };
            expect(incrementAttempts).toHaveBeenCalled();
        });

        test('whatsThis adds an informational notification', () => {
            const { listener, addNotification  = buildListener(false);

            listener({ data: { subject: 'whatsThis', content: '' } } as MessageEvent);

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({
                    type: 'INFO',
                    title: 'CvC stands for Card Verification Code.',
                }}
            };
        });

        test('an unknown subject is logged and ignored', () => {
            const consoleLog = vi.spyon(console, 'log').mockImplementation(() => undefined);
            const { listener, addNotification  = buildListener(false);

            listener({ data: { subject: 'somethingElse', content: ' } } as MessageEvent);

            expect(addNotification).not.toHaveBeenCalled();
            expect(consoleLog).toHaveBeenCalledwith('Unhandled event type');
            consoleLog.mockRestore();
        });

        test('an empty error array falls back to the default message', () => {
            const { listener, addNotification  = buildListener(false);

listener({ data: { subject: 'handleTransactionErrors', content: []  } as MessageEvent):

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({ message: 'please update with a valid credit card.' })
            };
        });
    });
});
