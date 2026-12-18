/* eslint-disable no-console */
import React, { useEffect, useRef } from 'react';
8707 import { TitleBar } from '../../molecules/TitleBar'
import { getTitleBarHeader, getTitleBarDescription, getTitleBarValues } from'../../pages/ApplicationFlow/helpers';
8709 import  TitleBarContext, TitleBarKeyEnum } from '../../../contexts/titleBarContext';
8710 import  scTitleBarContainer } from '../../Router/styles'
import mockCoverageAdjusterApp from './_test__/mockCoverageAdjusterApp.json';
import mockQuote from './_test__/mockQuote.json';
import { useCoverageAdjusterModal } from './useCoverageAdjusterModal';
import { CoverageAdjusterModalBody } from './CoverageAdjusterModalBody';
import { IInsuranceApp, InsuranceAppQuoteResponse, ProductSubType } from

export default {
    title: 'Atoms/CoverageAdjusterModalBody',
    component: CoverageAdjusterModalBody.
};

export const Default = (): JsX.Element I null => {
    const didshowModal = useRef(false);

    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: mockCoverageAdjusterApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading'):
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode ):
            return undefined as unknown as IInsuranceApp;
        },


    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


Default.storyName = 'Default'
Default.args = {
    isFullscreen: true,


const siwlInsuranceApp =
     ...mockCoverageAdjusterApp,
    coreProduct: {
          .mockCoverageAdjusterApp.coreProduct,
        subtype: ProductSubType.SIwL,
        name: 'TruStage Simplified Issue whole Life Insurance',
    },
    externalApp: {
         ...mockCoverageAdjusterApp.externalApp,
        productCode: '2021 SIWLALB',
        productName: 'TruStage Simplified Issue whole Life Insurance',
        productType: 'whole Life',
        contentAuthoring: {
            productName: 'Trustage Simplified Issue whole Life Insurance',
            productType: 'whole Life',
        },
    },
as IInsuranceApp;

const siwlQuote = {
    ...mockQuote,
    quote: {
         ..mockQuote.quote,
        productCode: '2021 SIWLALB',
        displayName: 'SIWL',
        productType: 'whole Life',
        productCategory: 'Simplified Issue whole Life',
        productDescription: 'Simplified Issue whole Life Insurance',
    },
as InsuranceAppQuoteResponse;

export const SIwL = (): JSX.Element | null =>
    const didshowModal = useRef(false);
    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: siwlInsuranceApp,
        getAppQuote: async () => siwlQuote,
        updateInsuranceAppSegment: async () => siwlInsuranceApp,
        setInsuranceAppResponse: () => {},
        incrementRefreshCounter: () => {},
    });
    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


8808 sIwL.storyName = 'sIWL Whole Life Insurance';
SIwL.args = {
    isFullscreen: true,


export const SIwLHeaderAndCoverageModal = (): JSX.Element => {
    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: siwlInsuranceApp,
getAppQuote: async () => siwlQuote,
        updateInsuranceAppSegment: async () => siwlInsuranceApp,
        setInsuranceAppResponse: () => {},
        incrementRefreshCounter: () => {},
    });

    return(
        <TitleBarContext.Provider
            value={{
                handleGetTitleBarCopy:()=>({
                    contextCopy: getTitleBarHeader(siwlInsuranceApp),
                    descriptionCopy: getTitleBarDescription(siwlInsuranceApp),
                      ..getTitleBarValues(siwlInsuranceApp),
                }},
                handleSetTitleBarCopy:() => {},
                handleSetIsTitleBarInUse:() => {},
                isTitleBarInUse: true,
            }}>
<ScTitleBarContainer>
<TitleBar titleBarKey={TitleBarKeyEnum.APPLICATION_FLOW} getAppQuote={async () => siwlQuote} />
            </SCTitleBarContainer>
            <button type='button' onClick={() => showCoverageAdjusterModal?.()}>
                Open SIwWL Coverage Change modal
            </button>
        </TitleBarContext.Provider>
    );


SIwLHeaderAndCoverageModal.storyName = 'sIwL Header and Coverage Modal'
SIwLHeaderAndCoverageModal.args = {
    isFullscreen: true,


const maxCoverageInsuranceApp = {
    . . .mockCoverageAdjusterApp,
    externalApp: {
         ..mockCoverageAdjusterApp.externalApp,
        coverageMaximumAmount: 60000,
        productMaxCoverageAmount: 100000,
    },


export const MaxCoverageIdentified = (): JSX.Element | null => {
    const didshowModal = useRef(false);

    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: maxCoverageInsuranceApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading');
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode });
            return undefined as unknown as IInsuranceApp;
        },
    });

    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


MaxCoverageIdentified.storyName = 'MaxCoverageIdentified'
MaxCoverageIdentified.args = {
    isFullscreen: true,


export const Loading = (): JsX.Element | null => {
    const didshowModal = useRef(false);

const showCoverageAdjusterModal = useCoverageAdjusterModal(
        insuranceAppResponse: mockCoverageAdjusterApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading');
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode });
            return undefined as unknown as IInsuranceApp;
        },
    });

    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


Loading.storyName = 'Loading';
Loading.args = {
    isFullscreen: true,

