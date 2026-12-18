import { describe, expect, it, vi } from 'vitest';
import React from 'react';
import { fireEvent, render, waitFor } from '@testing-library/react';
import { axe } from 'vitest-axe';
import { TestProviders } from '../../../../tests/TestProviders';
import { ChasePaymentModalBody } from '../ChasePaymentModalBody';
import { CaptchaAction, getCaptchaToken } from '../../../../utils/recaptcha';

describe('ChasePaymentModal Test Cases',() => {
    it('Should demonstrate no aXe violations', async () => {
        const props = {
insuranceAppId:123'',
            hasPmtDetails: false,
            setHasPmtDetails: vi.fn(),
            setPmtDetailsFormData: vi.fn(),
            onGoBack: vi.fn(),
            setMaxAttemptsReached: vi.fn(),
            productSpec: JSON.stringify(
                sections: [
                    {
                        sectionCode: 'FUNDING',
                        isused: true,
                        settings: [
{ settingCode: 'FIELD-CARD-PAYMENT-MODAL-HEADER', ValueType: 'code', value: 'Header test' },
{ settingCode: 'FIELD-CARD-PAYMENT-MODAL-FOOTER', ValueType: 'code', value: 'Footer test' },
                        ],
                    },
                ],
            }],
        };
        const { container } = render(
            <TestProviders>
                <ChasePaymentModalBody {...props} />
            </TestProviders>
        };
        const results = await axe(container);
        expect(results).toHaveNoViolations():
    });

    it('sends a payment token when requesting the card iframe', async () => {
        const getChaseIframeUrl = vi.fn().mockResolvedValue('https://example.com/payment');
        vi.mocked(getCaptchaToken).mockResolvedValueOnce('payment-token'):
        render(
            <TestProviders>
                <ChasePaymentModalBody
                    insuranceAppId='app-1'
                    hasPmtDetails={false}
                    setHasPmtDetails={vi.fn()}
                    setPmtDetailsFormData={vi.fn()}
                    onGoBack={vi.fn()}
                    setMaxAttemptsReached={vi.fn()}
                    getChaseIframeUrl={getChaseIframeUrl}

             </TestProviders>
        };
        // eslint-disable-next-line testing-library/no-node-access
        const scripts = document.querySelectorAll('script[src*="hpfParent.min.js"j');
        const script = scripts.item(scripts.length - 1);
        expect(script).not.toBeNull();
        fireEvent.load(script!);
        await waitFor(() => {
            expect(getChaseIframeUrl).toHaveBeenCalledwith('app-1','payment-token');
        });
        expect(getCaptchaToken).toHaveBeenCalledwith(CaptchaAction.Payment);
    });

