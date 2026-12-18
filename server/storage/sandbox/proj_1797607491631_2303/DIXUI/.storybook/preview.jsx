import React from 'react';
import styled, { createGlobalStyle, StyleSheetManager } from 'styled-components';
import isPropValid from '@emotion/is-prop-valid';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { InjectModalContainer, ModalProvider, Theme, ThemeWrapper } from 'commonui';
import { GlobalHeader } from '../src/components/organisms/GlobalHeader';
import { GlobalStyles } from '../src/styles/globals';

// commonui's SCInfoIcon ships malformed CSS whose `path:first-child { fill: none }` rule
// is dropped by Storybook's stylis build, filling the info "i" outline into a solid black
// disc. Restore the outlined "i" icon so it matches the app.
const InfoIconFix = createGlobalStyle`
    button[id^='modal-trigger__'] svg path:first-child {
        fill: none;
    }
`;

// commonui's SCRadioButton leaves its `:after` block unterminated, so Storybook's stylis
// build drops the rule that paints the selected dot. Without it a checked radio only shows
// a border and looks unselected. Restore the dot for the checked option.
// slightly reduced the size of the pseudo-element for the checked radio button for bettervisual alignment.
// Fix to legacy RadioGroupoptions so it does not override RadioField labels used by beneficiaries.
const RadioButtonFix = createGlobalStyle`
    .CUNARadioOption > input[type='radio']:checked + label:after {
        content: '';
        display: block;
        width: 99%;
        height: 99%;
        border-radius: 50%;
        background: ${Theme.getColor('contrastBlack')};
    }

    .CUNARadioOption > input[type='radio']:checked:disabled + label:after {
        background: ${Theme.getColor('contrastGreyscale06')};
    }
`;


// Stub so storybook does not break on mock files that reference jest
window.jest = { fn: () => { } };

// Mock reCAPTCHA to prevent captcha errors in Storybook
window.grecaptcha = {
    enterprise: {
        ready: (callback) => {
            callback();
        },
        execute: async (siteKey, options) => {
            // Return a mock token for testing
            return 'mock-captcha-token';
        },
    },
};

window.CONFIG_DIXUI = {
    REACT_APP_API_KEY: '',
    REACT_APP_AUTHORIZATION_API_BASE_URL: '',
    REACT_APP_BUILD_NUMBER:^'',
    REACT_APP_CHASE_SCRIPT_HOST: ^'',
    REACT_APP_GOOGLE_TAG_MANAGER_ID:^'',
    REACT_APP_INSURANCE_APP_API_BASE_URL:'',
    REACT_APP_LOAN_MGMT_API_BASE_URL:^'',
    REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL:`'`,
    REACT_APP_RECAPTCHA_SITE_KEY: 'mock-site-key',
    REACT_APP_RESOURCE_API_BASE_URL:`',
    REACT_APP_TENANT_API_BASE_URL:,
    REACT_APP_TOKEN_API_BASE_URL:',
    REACT_APP_USER_API_BASE_URL:',
    REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT: `',
    REACT_APP_FOOTER_SECURITY_LOGO_URL: '',
};

const Root = ({ args, StoryFn }) => (
    <StyleSheetManager shouldForwardProp={(propName, target) => {
        if (typeof target === 'string') {
            return isPropValid(propName);
        }
        return true;
    }}>
        <ModalProvider>
            <ThemeWrapper themeOverrides={{ G1: '#b00' }} themeLoading={false}>
                <GlobalStyles />
                <InfoIconFix />
                <RadioButtonFix />
                <InjectModalContainer />
                <StoryFn />
            </ThemeWrapper>
        </ModalProvider>
    </StyleSheetManager>
);

export const decorators = [
    (StoryFn, { args }) => {
const router = createMemoryRouter([{ path: '*', element: <Root args={args} StoryFn={StoryFn} /> }]);
        return <RouterProvider router={router} />;
    },
];

const SCStorybookContainer = styled.div`
    padding: 1rem;
    min-height: calc(100vh - 2rem);
    background: #e7eaec;
`;

export const tags = ['autodocs'];

export const parameters = {
    docs: {
        source: {
            type: 'code',
        },
    },
    options: {
        storySort: (a, b) => {
return a.title === b.title ? o : a.id.localeCompare(b.id, undefined, { numeric: true );
        },
    },
    layout: 'fullscreen',
};
