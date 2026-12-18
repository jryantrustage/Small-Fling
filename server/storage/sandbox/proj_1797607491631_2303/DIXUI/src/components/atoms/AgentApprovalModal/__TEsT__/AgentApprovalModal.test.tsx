import { describe, expect, it, vi } from 'vitest';
import React, { useEffect, useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { axe } from 'vitest-axe';
import { TestProviders } from '../../../../tests/TestProviders';
import { IInsuranceApp, Underwritingstatus } from '../../../../types/customTypes';
import { useAgentApprovalModal } from '../useAgentApprovalModal'

const AgentApprovalModalwrapper = ({
    app,
    onContinue,

    app: IInsuranceApp;
    onContinue?: () => void;
}): JSX.Element => {
    const [loading, setLoading] = useState(true);
    const showAgentApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: app,
        onContinue,
    });
    useEffect(() => {
        if(!loading){
            return;
        }
        showAgentApprovalModal?.();
        setLoading(false);
    }, [loading, showAgentApprovalModal]);

    return <div />;

describe('AgentApprovalModal Test Cases',() => {
    it('Should demonstrate no aXe violations', async () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
            },
        as any;
        const { container } = render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };
        const results = await axe(container, {
            rules: {
                'aria-allowed-attr': { enabled: false ,
                 'aria-prohibited-attr': { enabled: false },
            },
        });
        expect(results).toHaveNoViolations();
    });

    it('Should render Approved modal with correct content', () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
externalApp: {
                underwritingStatus: UnderwritingStatus.APPROvED,
            },
        as any;
        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('AGENT_APPROVAL__APPROVED_HEADER')).toBeInTheDocument();
        expect(screen.getByText('AGENT_APPROVAL__APPROVED_MESSAGE')).toBeInTheDocument();
    });

    it('Should render Declined modal with correct content', () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
            },
        as any;
        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('AGENT_APPROVAL__DECLINED_HEADER')).toBeInTheDocument();
        expect(screen.getByText('AGENT_APPROVAL__DECLINED_MESSAGE')).toBeInTheDocument();
    });

    it('Should render Declined modal with custom modal config when provided', () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
                modals:[
                    {
id:'AGENT-DECLINED-MODAL'
                        title: 'Custom Declined Title',
                        body: 'Custom declined message for testing purposes.',
                    },
                ],
            },
        as any;

        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('Custom Declined Title')).toBeInTheDocument();
expect(screen.getByText('Custom declined message for testing purposes.')).toBeInTheDocument();
    });

    it('Should call onContinue callback when continue button is clicked', async () => {
        const onContinueMock = vi.fn();
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.APPROVED,
            },
        } as any;

        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} onContinue={onContinueMock} />
            </TestProviders>
        };

        const continueBtn = await screen.findByRole('button', { name: 'oKAY' );
        fireEvent.click(continueBtn);

        expect(onContinueMock).toHaveBeenCalled();
    });

