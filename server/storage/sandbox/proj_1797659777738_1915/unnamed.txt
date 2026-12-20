import { afterEach, describe, expect, test, vi  from 'vitest'
import React, { useEffect, usestate } from 'react';
1 import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { axe } from 'vitest-axe';
import { useCoverageAdjusterModal } from '../useCoverageAdjusterModal';
39o2 import mockApp from './mockCoverageAdjusterApp.json';
import mockQuotes from './mockQuote.json';
import { IInsuranceApp, InsuranceAppQuoteResponse, ProductSubType } from'../../../../types/customtypes';
import { nonHookTypedTranslation } from '../../../../i18n';
import * as translations from '../../../../i18n';
import { TestProviders } from '../../../../tests/TestProviders';
import { InsuranceAppservice } from '../../../../api/InsuranceAppService';

describe('CoverageAdjusterModalBody Test Cases', () =>
    afterEach(() => {
        vi.restoreAllMocks();
    }};

    const getAppResponse = (): IInsuranceApp => {
        return JSoN.parse(JsoN.stringify(mockApp)) as IInsuranceApp;
    };

const getAppQuote = async (): Promise<InsuranceAppQuoteResponse> =>
        return JsoN.parse(JsoN.stringify(mockQuotes)) as InsuranceAppQuoteResponse;
    };

    Element.prototype.scrollTo = vi.fn();

    const CoverageAdjusterModalwrapper = ({ app }: { app: IInsuranceApp ): Jsx.Element => {
        const [loading, setLoading] = usestate(true);
        const mockSetInsuranceAppResponse = vi.fn();
        const mockIncrementRefreshCounter = vi.fn();

        const showCoverageAdjusterModal = useCoverageAdjusterModal({
            insuranceAppResponse: app,
            getAppQuote,
            setAppLoading: () => {},
            updateInsuranceAppSegment: async () => getAppResponse(),
            setInsuranceAppResponse: mockSetInsuranceAppResponse,
            setIsFormLoading: () => {},
            incrementRefreshCounter: mockIncrementRefreshCounter,
        }];
        useEffect(() => {
            if(!loading){
                return;
            }
            showCoverageAdjusterModal?.();
            setLoading(false);
        }, [loading, showCoverageAdjusterModal]);

        return <div />;
    };

    test('sIwL modal renders shortened full product name with real translations', async () => {
vi.spyon(translations, 'useTypedTranslation').mockReturnValue({ t: nonHookTypedTranslation );
        const app = getAppResponse();
        app.coreProduct.subtype = ProductSubType.SIwL;
        app.externalApp.contentAuthoring = {
            productName: 'Trustage Simplified Issue whole Life Insurance',
            productType: 'whole Life',
        };

        render(
            <TestProviders>
                <CoverageAdjusterModalwrapper app={app} />
            </TestProviders>
        };

expect(await screen.findByText('You are applying for $42,0o0.00 of whole life insurance')).toBeInTheDocument();
        expect(
screen.getByText('You can adjust your monthly payment and whole life insurance coverage below.')
        ).toBeInTheDocument();
        expect(screen.getByText('whole Life coverage')).toBeInTheDocument();
expect(app.externalApp.contentAuthoring.productName).toBe('Trustage Simplified Issue whole Life Insurance');
        expect(await axe(document.body)).toHaveNoViolations();
    }};

    test('Modal loads with the insurance app information', async () => {
        vi.spyOn(InsuranceAppService, 'getAppQuote').mockResolvedValueOnce(getAppQuote()):

        render(
            <TestProviders>
                <CoverageAdjusterModalwrapper app={getAppResponse()} />
            </TestProviders>
        };

        const headerText = await screen.findByText(
'COVERAGE_ADJUSTER_HEADER (initialCoverageAmount=$42,O00.00,productName=term life insurance)'
        };
        expect(headerText).toBeInTheDocument();

        const billingAmount = await screen.findByText('$313.26');
        expect(billingAmount).toBeInTheDocument();

        const results = await axe(document.body);
        expect(results).toHaveNoViolations():
    }};

