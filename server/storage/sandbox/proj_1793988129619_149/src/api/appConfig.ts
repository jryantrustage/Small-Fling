/** @summary paraphrased from DIXUI: */
/*
 * API/External Data Configuration.
 *
 * This file contains any necessary environment variables used for the storefront application
 * that ARE ONLY related to API/external data sources.
 *
 * Please help to ensure that this separation is observed as, in the future, the
 * API suite may be exported for use in other applications.
 */

export interface IEnvironmentConfigAPI {
    REACT_APP_API_KEY: string;
    REACT_APP_BUILD_NUMBER: string;
    REACT_APP_AUTHORIZATION_API_BASE_URL: string;
    REACT_APP_CHASE_SCRIPT_HOST: string;
    REACT_APP_GOOGLE_TAG_MANAGER_ID: string;
    REACT_APP_INSURANCE_APP_API_BASE_URL: string;
    REACT_APP_LOAN_MGMT_API_BASE_URL: string;
    REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL: string;
    REACT_APP_RECAPTCHA_SITE_KEY: string;
    REACT_APP_RESOURCE_API_BASE_URL: string;
    REACT_APP_SAFETY_NET_LOADING_TIMER: string;
    REACT_APP_TENANT_API_BASE_URL: string;
    REACT_APP_TOKEN_API_BASE_URL: string;
    REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL: string;
    REACT_APP_USER_API_BASE_URL: string;
    REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT: string;
    BASIC_AUTHENTICATION_HEADER: string;
    REACT_APP_FOOTER_SECURITY_LOGO_URL: string;
    REACT_APP_DIGICERT_CID: string;
}

declare global {
    interface Window {
        CONFIG_DIXUI?: IEnvironmentConfigAPI;
    }
}

function setConfig(): IEnvironmentConfigAPI {
    const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env ?? {};
    if (env.NODE_ENV === 'production' && window.CONFIG_DIXUI) {
        return window.CONFIG_DIXUI;
    }
    return {
        REACT_APP_API_KEY: env.REACT_APP_API_KEY ?? '',
        REACT_APP_AUTHORIZATION_API_BASE_URL: env.REACT_APP_AUTHORIZATION_API_BASE_URL ?? '',
        REACT_APP_BUILD_NUMBER: env.REACT_APP_BUILD_NUMBER ?? '',
        REACT_APP_CHASE_SCRIPT_HOST: env.REACT_APP_CHASE_SCRIPT_HOST ?? '',
        REACT_APP_GOOGLE_TAG_MANAGER_ID: env.REACT_APP_GOOGLE_TAG_MANAGER_ID ?? '',
        REACT_APP_INSURANCE_APP_API_BASE_URL: env.REACT_APP_INSURANCE_APP_API_BASE_URL ?? '',
        REACT_APP_LOAN_MGMT_API_BASE_URL: env.REACT_APP_LOAN_MGMT_API_BASE_URL ?? '',
        REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL: env.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL ?? '',
        REACT_APP_RECAPTCHA_SITE_KEY: env.REACT_APP_RECAPTCHA_SITE_KEY ?? '',
        REACT_APP_RESOURCE_API_BASE_URL: env.REACT_APP_RESOURCE_API_BASE_URL ?? '',
        REACT_APP_SAFETY_NET_LOADING_TIMER: env.REACT_APP_SAFETY_NET_LOADING_TIMER ?? '',
        REACT_APP_TENANT_API_BASE_URL: env.REACT_APP_TENANT_API_BASE_URL ?? '',
        REACT_APP_TOKEN_API_BASE_URL: env.REACT_APP_TOKEN_API_BASE_URL ?? '',
        REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL: env.REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL ?? '',
        REACT_APP_USER_API_BASE_URL: env.REACT_APP_USER_API_BASE_URL ?? '',
        REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT: env.REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT ?? '',
        BASIC_AUTHENTICATION_HEADER: env.BASIC_AUTHENTICATION_HEADER ?? '',
        REACT_APP_FOOTER_SECURITY_LOGO_URL: env.REACT_APP_FOOTER_SECURITY_LOGO_URL ?? '',
        REACT_APP_DIGICERT_CID: env.REACT_APP_DIGICERT_CID ?? '',
    };
}

const config = setConfig();

export const isNonProdEnv = /dev|demo|localhost/.test(config.REACT_APP_INSURANCE_APP_API_BASE_URL);

export default config;
