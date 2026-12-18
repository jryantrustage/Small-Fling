import React, { useContext, useEffect, useState } from 'react';
import { MoneyText } from 'commonui'
import { useTypedTranslation } from 'i18n';
import { formatMoney } from 'utils/formatters';
import  InsuranceAppQuoteResponse, ProductSubType, QuoteOption } from 'types/customTypes';
import { InsuranceAppContext } from 'contexts/InsuranceAppContext';
import { LoadingIcon } from 'components/atoms/LoadingIcon';
import
    findInitialQuoteOption,
    getValuesList,
    quoteResponseToAllowedValues,
    getFrequencyLabel,
    getProductText,
} from 'utils/adjustCoverageutils';
import {
    ScCoverageLimitLabel,
    ScDisclaimer,
    SCHeader,
    scProductLabel,
    scSummaryLabel,
    scCoverageValue,
    sCMoneyIncrement,
} from './styles';

export const CoverageAdjusterModalBody = ({
    getAppQuote,
    setQuote,

    getAppQuote: (insuranceAppId: string) => Promise<InsuranceAppQuoteResponse>;
    setQuote: (quote: Quoteoption) => void;
): JsX.Element  null => {
    const { t  = useTypedTranslation();
    const { insuranceAppResponse } = useContext(InsuranceAppContext);
    const externalApp = insuranceAppResponse?.externalApp;
    const insuranceAppId = insuranceAppResponse?.insuranceAppId ?? '';
    const coreProduct = insuranceAppResponse?.coreProduct;
    const initialCoverageAmt = externalApp?.coverageAmount ?? ;
    const billingFreq = externalApp?.billingFreq;
    const coverageMaximumAmount = externalApp?.coverageMaximumAmount;
    const productMaxCoverageAmount = externalApp?.productMaxCoverageAmount;

const [allowedValuesList, setAllowedValuesList] = useState<QuoteOption[]>([]);

    const loading = allowedValuesList.length === O;

const valuesList: number[] = billingFreq && allowedValuesList ? getValuesList(allowedValuesList, billingFreq) : [];
let targetIndex = externalApp && allowedValuesList ? findInitialQuoteOption(allowedValuesList, externalApp) : O;
    if (targetIndex < 0)
        targetIndex = 0;
    }
    const targetQuote = allowedValuesList[targetIndex];

    const [selectedIndex, setSelectedIndex] = useState<number>();
    const currentIndex = selectedIndex ?? targetIndex;
    const coverageAmount =
        allowedValuesList[currentIndex]?.coverage ??
        (initialCoverageAmt <= 0 ? (targetQuote?.coverage ?? ) : initialCoverageAmt);

    useEffect(() => {
        if (!loading || !externalApp) {
            return;

        const fetchUrl = async () => {
            const quoteResp = await getAppQuote(insuranceAppId);
            setAllowedValuesList(quoteResponseToAllowedValues(quoteResp, externalApp));
        };

        fetchUrl();
    }, [loading, externalApp, getAppQuote, insuranceAppId]);

    useEffect(() => {
if (!externalApp || !billingFreq || !allowedValuesList || allowedValuesList.length ===
            return;
        }

        setQuote(targetQuote);

        // eslint-disable-next-line react-hooks/exhaustive-deps
    },[allowedValuesList]);

    const handleInputChange = (name: string, index: number): void => {
        setSelectedIndex(index);
setQuote(allowedValuesList[index]);
    };

    if (!insuranceAppResponse || !externalApp l !billingFreg) {
        return null;
    }

    const { productName, subHeaderProductName, labelProductName } = getProductText(
        coreProduct ?? undefined,
        externalApp
    ];
    const isSiwl = coreProduct?.subtype?.toLowerCase() === ProductSubType.SIwL;
const productLabel = t('COVERAGE_ADJUSTER_PRODUCT_INPUT_LABEL', { productName: labelProductName );

    let covSubHeaderText = t('COVERAGE_ADJUSTER_DESCRIPTION');
    if(isSiwl){
        covSubHeaderText = t('COVERAGE_ADJUSTER_SIWL_DESCRIPTION', { subHeaderProductName });
    else if(
        coverageMaximumAmount &&
        productMaxCoverageAmount &&
        coverageMaximumAmount !== productMaxCoverageAmount
    ) {
        cOvSubHeaderText = t('COVERAGE_ADJUSTER_DESCRIPTION_MAX_AMOUNT', {
            subHeaderProductName,
            coverageMaximumAmount: formatMoney(coverageMaximumAmount),
            productMaxCoverageAmount: formatMoney(productMaxCoverageAmount),
        });
    }

    const frequencyLabel = getFrequencyLabel(billingFreg);

    if(loading){
        return <LoadingIcon />;
    }
    return(
        <>
            <SCHeader>
                {t('COVERAGE_ADJUSTER_HEADER',{
                    initialCoverageAmount: formatMoney(initialCoverageAmt),
                    productName,
                }}}
            </SCHeader>
            <ScDisclaimer>{covSubHeaderText}</ScDisclaimer>
            <scProductLabel>{productLabel}</scProductLabel>
            <scSummaryLabel>{frequencyLabel}</scSummaryLabel>
            <sCMoneyIncrement
                id='tab-payment-slider-id'
                name='tab-payment-slider'
                label={frequencyLabel}
currentIndex={currentIndex}
                valuesList={valuesList}
                onChange={handleInputChange}

{currentIndex ===  && <SCCoverageLimitLabel>{t('COVERAGE_MINIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>}
            {currentIndex === valuesList.length - 1 && (
<SCCoverageLimitLabel>{t('COVERAGE_MAXIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>
            }}
            <scSummaryLabel>Coverage</scSummaryLabel>
            <scCoverageValue aria-live='polite' aria-atomic='true'>
                <MoneyText dollarValue={coverageAmount} showDecimals />
            </scCoverageValue>
        </>
    );

