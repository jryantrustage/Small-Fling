import React from 'react';
import { ICON_TYPES, NotificationDisplay, NotificationType } from 'commonui';
import appConfig from 'api/appConfig';
import { ChaseTransactionErrorEvent } from './types';

const CHASE_LOAD_SCRIPT_HOST = appConfig.REACT_APP_CHASE_SCRIPT_HOST;
const CHASE_LOAD_SCRIPT_PATH = 'includes/hpfParent.min.js';

const formatErrorMessage = (
    errorContent: ChaseTransactionErrorEvent | ChaseTransactionErrorEvent[]
): JSX.Element | string => {
    if (!errorContent) {
        return 'Please update with a valid credit card.';
    }
    const errorArray = !Array.isArray(errorContent) ? [errorContent] : errorContent;
    if (errorArray.length === 0) {
        return 'Please update with a valid credit card.';
    }
    return (
        <div>
            <p>Please fix the following issues:</p>
            <ul>
                {errorArray.map((it, idx) => (
                    <li key={`${it.field}-${it.status_code}-${idx}`}>{it.status_message}</li>
                ))}
            </ul>
        </div>
    );
};

export const getChaseIframeLoadScript = (): string => {
    return `${CHASE_LOAD_SCRIPT_HOST}/${CHASE_LOAD_SCRIPT_PATH}`;
};

/**
 * Disables default event handling functions that the Chase payment iframe configures.
 * Currently overrides `handleTransactionErrors` and `handlePaymentErrors` to prevent
 * unwanted browser alerts, while attaching structured handlers via `createPaymentEventListener`.
 */
export const addWindowEventOverrides = (window: Window): void => {
    const cw = window as any;
    cw.handleTransactionErrors = () => {};
    cw.handlePaymentErrors = () => {};
};

export const removeWindowEventOverrides = (window: Window): void => {
    const cw = window as any;
    cw.handlePaymentErrors = null;
    cw.cancelPayment = null;
};

export interface NotificationFunctions {
    clearAllDisplayNotifications: (notification: any) => void;
    addNotification: (notification: any) => void;
}

export const createPaymentEventListener = (
    notificationFunctions: NotificationFunctions,
    setUID: (v: string) => void,
    hasPmtDetails: boolean,
    setHasPmtDetails: (v: boolean) => void,
    onGoBack: () => void,
    closeModal: () => void,
    incrementAttempts: () => void
): ((ev: MessageEvent<any>) => void) => {
    const { clearAllDisplayNotifications, addNotification } = notificationFunctions;

    return (event) => {
        const { subject, content } = event.data ?? {};
        const uId = content ? content.uid : undefined;
        switch (subject) {
            case 'init':
                break;
            case 'startPayment':
                clearAllDisplayNotifications('GLOBAL');
                break;
            case 'cancelPayment':
                if (!hasPmtDetails) {
                    onGoBack();
                }
                closeModal();
                break;
            case 'completePayment':
                setUID(uId);
                setHasPmtDetails(true);
                addNotification({
                    type: NotificationType.SUCCESS,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Payment successfully processed',
                    dismissable: true,
                    icon: ICON_TYPES.INFORMATION,
                });
                break;
            case 'handleTransactionErrors':
                addNotification({
                    type: NotificationType.ERROR,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Invalid payment information.',
                    message: formatErrorMessage(content),
                    dismissable: true,
                    icon: ICON_TYPES.ERROR,
                    errorCode: 'ERR_CC_PAYMENT_INFO',
                });
                incrementAttempts();
                break;
            case 'handlePaymentErrors':
                addNotification({
                    type: NotificationType.ERROR,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Invalid payment information.',
                    message: formatErrorMessage(content),
                    dismissable: true,
                    icon: ICON_TYPES.ERROR,
                    errorCode: 'ERR_CC_PAYMENT_INFO',
                });
                incrementAttempts();
                break;
            case 'whatsThis':
                addNotification({
                    type: NotificationType.INFO,
                    display: NotificationDisplay.GLOBAL,
                    title: 'CVC stands for Card Verification Code.',
                    message:
                        'The CVC is usually the last three digits on the signature strip on the back of the card, but it can also be a four-digit code on the front of an American Express card.',
                    dismissable: true,
                    icon: ICON_TYPES.INFO_BLUE,
                });
                break;
            default:
                // eslint-disable-next-line no-console
                console.log('Unhandled event type');
                break;
        }
    };
};
