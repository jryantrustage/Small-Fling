import React, { useContext, useEffect, useState } from 'react';
import { MoneyText } from 'commonui';
import { useTypedTranslation } from 'i18n';
import { formatMoney } from 'utils/formatters';
import { InsuranceAppQuoteResponse, QuoteOption } from 'types/customTypes';
import { InsuranceAppContext } from 'contexts/InsuranceAppContext';
import { LoadingIcon } from 'components/atoms/LoadingIcon';
import {
    findInitialQuoteOption,
    getValuesList,
    quoteResponseToAllowedValues,
    getFrequencyLabel,
    getProductText,
} from 'utils/adjustCoverageUtils';
import {
    SCCoverageLimitLabel,
    SCDisclaimer,
    SCHeader,
    SCProductLabel,
    SCSummaryLabel,
    SCCoverageValue,
    SCMoneyIncrement,
} from './styles';

export const CoverageAdjusterModalBody = ({
    getAppQuote,
    setQuote,
}: {
    getAppQuote: (insuranceAppId: string) => Promise<InsuranceAppQuoteResponse>;
    setQuote: (quote: QuoteOption) => void;
}): JSX.Element | null => {
    const { t } = useTypedTranslation();
    const { insuranceAppResponse } = useContext(InsuranceAppContext);
    const externalApp = insuranceAppResponse?.externalApp;
    const insuranceAppId = insuranceAppResponse?.insuranceAppId ?? '';
    const coreProduct = insuranceAppResponse?.coreProduct;
    const initialCoverageAmt = externalApp?.coverageAmount ?? 0;
    const billingFreq = externalApp?.billingFreq;
    const coverageMaximumAmount = externalApp?.coverageMaximumAmount;
    const productMaxCoverageAmount = externalApp?.productMaxCoverageAmount;

    const [loading, setLoading] = useState(true);
    const [allowedValuesList, setAllowedValuesList] = useState<QuoteOption[]>([]);

    const [currentIndex, setCurrentIndex] = useState(0);
    const [coverageAmount, setCoverageAmount] = useState(initialCoverageAmt);

    const [valuesList, setValuesList] = useState<number[]>([]);

    useEffect(() => {
        if (!loading || !externalApp) {
            return;
        }
        const fetchUrl = async () => {
            const quoteResp = await getAppQuote(insuranceAppId);
            setAllowedValuesList(quoteResponseToAllowedValues(quoteResp, externalApp));
        };

        fetchUrl();
    }, [loading, externalApp, getAppQuote, insuranceAppId]);

    useEffect(() => {
        if (!externalApp || !billingFreq || !allowedValuesList || allowedValuesList.length === 0) {
            return;
        }

        setValuesList(getValuesList(allowedValuesList, billingFreq));

        let targetIndex = findInitialQuoteOption(allowedValuesList, externalApp);
        if (targetIndex < 0) {
            targetIndex = 0;
        }
        setCurrentIndex(targetIndex);

        const targetQuote = allowedValuesList[targetIndex];
        setCoverageAmount(targetQuote.coverage);
        setQuote(targetQuote);
        setLoading(false);

        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [allowedValuesList]);

    const handleInputChange = (_name: string, index: number): void => {
        const selectedOption = allowedValuesList[index];
        if (!selectedOption) {
            return;
        }
        setCurrentIndex(index);
        setCoverageAmount(selectedOption.coverage);
        setQuote(selectedOption);
    };

    if (!insuranceAppResponse || !externalApp || !billingFreq) {
        return null;
    }

    const { productName, subHeaderProductName, labelProductName } = getProductText(
        coreProduct ?? undefined,
        externalApp
    );
    const productLabel = t('COVERAGE_ADJUSTER_PRODUCT_INPUT_LABEL', { productName: labelProductName });

    if (loading) {
        return <LoadingIcon />;
    }

    const covSubHeaderText =
        coverageMaximumAmount &&
        productMaxCoverageAmount &&
        coverageMaximumAmount !== productMaxCoverageAmount
            ? t('COVERAGE_ADJUSTER_DESCRIPTION_MAX_AMOUNT', {
                  subHeaderProductName,
                  coverageMaximumAmount: formatMoney(coverageMaximumAmount),
                  productMaxCoverageAmount: formatMoney(productMaxCoverageAmount),
              })
            : t('COVERAGE_ADJUSTER_DESCRIPTION');

    const frequencyLabel = getFrequencyLabel(billingFreq);

    return (
        <>
            <SCHeader>
                {t('COVERAGE_ADJUSTER_HEADER', {
                    initialCoverageAmount: formatMoney(initialCoverageAmt),
                    productName,
                })}
            </SCHeader>
            <SCDisclaimer>{covSubHeaderText}</SCDisclaimer>
            <SCProductLabel>{productLabel}</SCProductLabel>
            <SCSummaryLabel>{frequencyLabel}</SCSummaryLabel>
            <SCMoneyIncrement
                id='tab-payment-slider-id'
                name='tab-payment-slider'
                label={frequencyLabel}
                currentIndex={currentIndex}
                valuesList={valuesList}
                onChange={handleInputChange}
            />
            {currentIndex === 0 && (
                <SCCoverageLimitLabel>{t('COVERAGE_MINIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>
            )}
            {currentIndex === valuesList.length - 1 && (
                <SCCoverageLimitLabel>{t('COVERAGE_MAXIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>
            )}
            <SCSummaryLabel>Coverage</SCSummaryLabel>
            <SCCoverageValue aria-live='polite' aria-atomic='true'>
                <MoneyText dollarValue={coverageAmount} showDecimals />
            </SCCoverageValue>
        </>
    );
};
