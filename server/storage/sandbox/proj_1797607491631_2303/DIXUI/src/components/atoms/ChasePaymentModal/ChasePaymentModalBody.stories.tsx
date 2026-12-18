import  useEffect, useRef } from 'react';
import { ChasePaymentModalBody } from './ChasePaymentModalBody'
import { useChasePaymentModal } from './useChasePaymentModal';

export default {
    title: 'Atoms/ChasePaymentModalBody',
    component: ChasePaymentModalBody.


export const Default = (): Jsx.Element I null => {
    const props = {
        insuranceAppId: '123',
        hasPmtDetails: false,
        setHasPmtDetails:() => {},
        setPmtDetailsFormData:()=> {},
        onGoBack:() => {},
        setMaxAttemptsReached: () => {},
        productSpec: JSON.stringify(
            sections: [
                {
                    sectionCode: 'FUNDING',
                    isused: true,
                    settings: [
                        {
                            settingCode: 'FIELD-CARD-PAYMENT-MODAL-HEADER',
                            valueType: 'code',
value: **NoTE:** app modal dimensions are different when in an iframe - please pop this story out into a separate window.'',
                        },
                        {
                             settingCode: 'FIELD-CARD-PAYMENT-MODAL-FOOTER',
                            valueType: 'code',
                            value: 'Footer test',
                        },
                    ],
                },
            ],
        }],
        getChaseIframeUrl: async () => '/chase-iframe.html',
    };

    const didshowModal = useRef(false);

    const showPaymentModal = useChasePaymentModal(props);

    const showPaymentModalRef = useRef(showPaymentModal);
    showPaymentModalRef.current = showPaymentModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showPaymentModalRef.current?.();
        }
    },[;

    return null;


Default.storyName = 'Default';
Default.args = {
    isFullscreen: true,

