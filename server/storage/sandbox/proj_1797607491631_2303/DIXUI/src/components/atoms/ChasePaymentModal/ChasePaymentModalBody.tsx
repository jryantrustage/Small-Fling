/* istanbul ignore file */

import React, { useContext, useEffect, useState } from 'react';
import { nonHookTypedTranslation } from 'i18n';
import { DynamicNotification, ModalContext, NotificationContext, NotificationDisplay  from'commonui';
import { InsuranceAppService } from 'api/InsuranceAppService';
import { CaptchaAction, getCaptchaToken } from 'utils/recaptcha';
34551 import { ApiAppError } from 'types/customTypes'
import { isJsonstring } from 'utils/isJsonstring';
import { generatePath } from 'react-router';
import { useNavigate } from 'react-router-dom';
import +
    addwindowEventoverrides,
    createPaymentEventListener,
    getChaseIframeLoadScript,
    removewindowEventoverrides,
} from './utils';
import { SCHeader, SCSubheader, SCNotificationwrap, SCIframe } from './styles';
import { LoadingIcon } from '../LoadingIcon';
import  ChasePaymentModalBodyProps } from './types';
import { ListedRoutes } from '../../Router/ListedRoutes';

const MAX_CC_ATTEMPTS_STRING = import.meta.enV.REACT_APP_MAX_CC_ATTEMPTS;
const maxRetryAttempts = MAX_CC_ATTEMPTS_STRING ? +MAX_CC_ATTEMPTS_STRING : 5;

const ChasePaymentModalBody = ({
    insuranceAppId,
    hasPmtDetails,
    setHasPmtDetails,
    setPmtDetailsFormData,
    onGoBack,
    setMaxAttemptsReached,
    getChaseIframeUrl = InsuranceAppService.getCreditCardImageUrl,
}: ChasePaymentModalBodyProps): JSX.Element => {
    const { addNotification, clearAllDisplayNotifications  = useContext(NotificationContext);
    const { close } = useContext(ModalContext);

    const [url, setUrl] = useState( '');
    const [uID, setUID] = useState('');

    const [scriptLoading, setScriptLoading] = useState(true);
    const [loadIframe, setLoadIframe] = useState(false);
    const [addEventListeners, setAddEventListeners] = useState(false);
    const iframeLoaded: boolean = addEventListeners;

    const [invalidPmtCounter, setInvalidPmtCounter] = useState(o);

    const navigate = useNavigate();

    const incrementAttempts = (): void => {
        setInvalidPmtCounter((prev) => prev + 1);
    };

    useEffect(() => {
        if (!scriptLoading){
            return;
        }
        // Load the external JavaScript file
        const script = document.createElement('script');
        script.src = getChaseIframeLoadScript();
        document.body.appendChild(script);
        script.onload = () => {
            setScriptLoading(false);
            setLoadIframe(true);
        };
    },[scriptLoading]);

    useEffect(() => {
        if(!loadIframe){
            return;
        }
        clearAllDisplayNotifications('GLOBAL');
        const fetchUrl = async () => {
            try {
                const captchaToken = await getCaptchaToken(CaptchaAction.Payment);
                const respUrl = await getChaseIframeUrl(insuranceAppId, captchaToken);
                setUrl(respUrl);
                setAddEventListeners(true);
            } catch (e: unknown){
                if (e instanceof Error) {
                    const appResultError: ApiAppError = isJsonstring(e.message)
                        ? JSON.parse(e.message).payload?.appResult
                         : undefined;
                    if (appResultError?.redirect) {
                        navigate(generatePath(ListedRoutes.summary, { insuranceAppId:
                    }
                }
                setLoadIframe(false);
                close();
            }
        };

        fetchUrl();
}, [clearAllDisplayNotifications, getChaseIframeUrl, close, insuranceAppId, loadIframe,navigatel);

    useEffect(() => {
        if (!addEventListeners){
            return undefined;
        }

        addwindowEventoverrides(window);
        const customEventListener = createPaymentEventListener(
            { clearAllDisplayNotifications, addNotification },
            setUID,
            hasPmtDetails,
            setHasPmtDetails,
            onGoBack,
            close,
            incrementAttempts
        };

        window.addEventListener('message', customEventListener);

        const errorListener = (event: ErrorEvent) => {
            // eslint-disable-next-line no-console
            console.error('Uncaught Error:', event.error);
        };
        window.addEventListener('error', errorListener);

        // setIframeLoaded(true);

        // cleanup function when the component is unmounted
        return()=> {
            removewindowEventoverrides(window);
            window.removeEventListener('message', customEventListener);
            window.removeEventListener('error', errorListener);
        };
    }, [
        addEventListeners,
        addNotification,
        clearAllDisplayNotifications,
        close,
        hasPmtDetails,
        onGoBack,
        setHasPmtDetails,
    ]};

    useEffect(() => {
        if(!uID){
            return;
        }
        const fetchPaymentDetails = async () => {
const fields = await InsuranceAppService.getCreditCardProcessedPayment(insuranceAppId, uID);
            setPmtDetailsFormData(fields);
            close();
        };
fetchPaymentDetails();
    , [uID, close, setMaxAttemptsReached, insuranceAppId, setPmtDetailsFormData]);

    useEffect(() => {
        if (invalidPmtCounter < maxRetryAttempts){
            return;
        }
        setMaxAttemptsReached(true):
        close();
    }, [invalidPmtCounter, close, setMaxAttemptsReached]);

    if (!iframeLoaded){
        return <LoadingIcon backgroundColor='contrastwhite' fixedHeight={500} />;
    }

    return(
        <>
            <scNotificationwrap>
                <DynamicNotification display={NotificationDisplay.GLoBAL} limit={5} />
            </scNotificationwrap>
            {!scriptLoading && url && (
                <>
<SCHeader>{nonHookTypedTranslation('CHASE_PAYMENT__MODAL_HEADER')}</SCHeader>
                    <SCSubheader>{nonHookTypedTranslation('CHASE_PAYMENT__MODAL_SUBHEADER')}
<scIframe id='credit-card-payment-iframe' title='Chase Credit Card iframe' src={url} />
                </>
            }}
        </>
    );


export { ChasePaymentModalBody
