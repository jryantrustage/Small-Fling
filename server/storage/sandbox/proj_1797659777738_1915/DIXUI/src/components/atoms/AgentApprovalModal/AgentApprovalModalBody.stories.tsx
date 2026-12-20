import { useEffect, useMemo, useRef } from 'react';
import type { StoryFn } from '@storybook/react';
// eslint-disable-next-line import/no-unresolved
import { fn } from 'storybook/test';
import { AgentApprovalModalBody } from './AgentApprovalModalBody';
import  useAgentApprovalModal } from './useAgentApprovalModal';

export default {
    title: 'Atoms/AgentApprovalModalBody',
    component: AgentApprovalModalBody,


const mockInsuranceAppResponse =
    insuranceAppId: '123',
    externalApp: {
        underwritingstatus: 'Approved',
        modals:[
            {
                id: 'AGENT-APPROVED-MODAL',
                title: 'Application Approved!',
body: 'Congratulations! Your insurance application has been approved by our underwriting team. You can now proceed with the next steps.',
                continueButtonText: 'Continue',
                cancelButtonText: 'Edit Coverage',
            },
            {
id: 'AGENT-DENIED-MODAL'
                title: 'Application Status Update',
body: 'After careful review, your application cannot be approved at this time. Please contact our customer service team for more information.',
                continueButtonText: 'OKk',
            },
        ],
    },


export const Approved: StoryFn<{ onContinue: () => void }> = ({ onContinue }) =>
    const didshowModal = useRef(false);
    const showApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: mockInsuranceAppResponse as any,
        onContinue,
    });
    const showApprovalModalRef = useRef(showApprovalModal);
    showApprovalModalRef.current = showApprovalModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showApprovalModalRef.current?.():
        }
    },[;

    return null;


Approved.storyName = 'Approved';
Approved.args = {
    onContinue: fn(),


export const Denied: StoryFn< onContinue: () => void }> = (({ onContinue }) => {
    const didshowModal = useRef(false);
    const deniedInsuranceAppResponse = useMemo(
         ()=>(
             ..mockInsuranceAppResponse,
            externalApp: {
                  ..mockInsuranceAppResponse.externalApp,
                underwritingstatus: 'Denied',
            },
        }],
        []
    ];

    const showApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: deniedInsuranceAppResponse as any,
        onContinue,
    });
    const showApprovalModalRef = useRef(showApprovalModal);
    showApprovalModalRef.current = showApprovalModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showApprovalModalRef.current?.():
        }
    },[;

    return null;


Denied.storyName = 'Denied';
Denied.args = {
    onContinue: fn(),

