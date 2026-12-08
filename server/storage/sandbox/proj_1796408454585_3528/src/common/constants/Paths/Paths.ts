import { ep, pp } from './helpers.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const BASE = '/v1';
const LIFE_BASE = '/life';
const LIFE = BASE + LIFE_BASE;
const PARTNER_BASE = '/partner';
const PARTNER = BASE + PARTNER_BASE;
const ORGANIZATION_BASE = '/organization';
const ORGANIZATION = BASE + ORGANIZATION_BASE;
const VOICE_SIGNATURE_BASE = '/voice-signature';
const VOICE_SIGNATURE = BASE + VOICE_SIGNATURE_BASE;
const DOCUMENTS_BASE = '/applications';
const DOCUMENTS = BASE + DOCUMENTS_BASE;

const Paths = {
    PATH: BASE,
    Health: {
        PATH: '',
        Info: ep(BASE, '/info', 'GET'),
        Health: ep(BASE, '/health', 'GET'),
        Live: ep(BASE, '/live', 'GET'),
    },
    Organization: {
        PATH: ORGANIZATION_BASE,
        Get: {
            ...ep(ORGANIZATION, '/:contractNumber', 'GET'),
            format: (contractNumber: string) => `${ORGANIZATION}/${pp(contractNumber)}`,
        },
    },
    Life: {
        PATH: LIFE_BASE,
        PostGenerateQuote: ep(LIFE, '/generate-quote', 'POST'),
        PostCreateApplication: ep(LIFE, '/applications', 'POST'),
        GetApplication: {
            ...ep(LIFE, '/applications/:appId', 'GET'),
            format: (appId: string) => `${LIFE}/applications/${pp(appId)}`,
        },
        UpdateApplication: {
            ...ep(LIFE, '/applications/:appId', 'PUT'),
            format: (appId: string) => `${LIFE}/applications/${pp(appId)}`,
        },
        PostStartEApp: ep(LIFE, '/start-eapp', 'POST'),
        GetHealthQuestionsRaw: {
            ...ep(LIFE, '/health-questions-raw', 'GET'),
            format: (productCode: string, state: string, additionalCoverage?: boolean) =>
                `${LIFE}/health-questions-raw?productCode=${pp(productCode)}&state=${pp(state)}${additionalCoverage ? `&additionalCoverage=${pp(additionalCoverage)}` : ''}`,
        },
        PostSubmitApplication: {
            ...ep(LIFE, '/submit-application/:appId', 'POST'),
            format: (appId: string) => `${LIFE}/submit-application/${pp(appId)}`,
        },
    },
    Documents: {
        PATH: DOCUMENTS_BASE,
        Content: {
            ...ep(DOCUMENTS, '/:appId/documents/:documentId/content', 'GET'),
            format: (appId: string, documentId: string) =>
                `${DOCUMENTS}/${pp(appId)}/documents/${pp(documentId)}/content`,
        },
    },
    Agents: {
        PATH: '',
        LicenseInfoGet: {
            ...ep(BASE, '/agent-license-info/:agentId', 'GET'),
            format: (agentId: string) => `${BASE}/agent-license-info/${pp(agentId)}`,
        },
        LicenseStatesGet: {
            ...ep(BASE, '/public/agent-license-states/:agentId', 'GET'),
            format: (agentId: string) => `${BASE}/public/agent-license-states/${pp(agentId)}`,
        },
    },
    Partner: {
        PATH: PARTNER_BASE,
        FinancialInstitutions: {
            ...ep(PARTNER, '/financial-institutions/:routingNumber', 'GET'),
            format: (routingNumber: string) =>
                `${PARTNER}/financial-institutions/${pp(routingNumber)}`,
        },
        Metadata: {
            ...ep(PARTNER, '/metadata/:partnercode', 'GET'),
            format: (partnercode: string) => `${PARTNER}/metadata/${pp(partnercode)}`,
        },
        Carriers: {
            ...ep(PARTNER, '/carriers', 'GET'),
        },
    },
    VoiceSignatures: {
        PATH: '',
        Start: ep(BASE, VOICE_SIGNATURE_BASE, 'POST'),
        Session: {
            ...ep(BASE, `${VOICE_SIGNATURE_BASE}/:sessionId`, 'GET'),
            format: (sessionId: string | number) => `${VOICE_SIGNATURE}/${pp(sessionId)}`,
        },
        Status: ep(BASE, '/voice-status/', 'GET'),
    },
} as const;

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default Paths;
