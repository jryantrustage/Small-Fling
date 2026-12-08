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
            format: (contractNumber) => `${ORGANIZATION}/${pp(contractNumber)}`,
        },
    },
    Life: {
        PATH: LIFE_BASE,
        PostGenerateQuote: ep(LIFE, '/generate-quote', 'POST'),
        PostCreateApplication: ep(LIFE, '/applications', 'POST'),
        GetApplication: {
            ...ep(LIFE, '/applications/:appId', 'GET'),
            format: (appId) => `${LIFE}/applications/${pp(appId)}`,
        },
        UpdateApplication: {
            ...ep(LIFE, '/applications/:appId', 'PUT'),
            format: (appId) => `${LIFE}/applications/${pp(appId)}`,
        },
        PostStartEApp: ep(LIFE, '/start-eapp', 'POST'),
        GetHealthQuestionsRaw: {
            ...ep(LIFE, '/health-questions-raw', 'GET'),
            format: (productCode, state, additionalCoverage) => `${LIFE}/health-questions-raw?productCode=${pp(productCode)}&state=${pp(state)}${additionalCoverage ? `&additionalCoverage=${pp(additionalCoverage)}` : ''}`,
        },
        PostSubmitApplication: {
            ...ep(LIFE, '/submit-application/:appId', 'POST'),
            format: (appId) => `${LIFE}/submit-application/${pp(appId)}`,
        },
    },
    Documents: {
        PATH: DOCUMENTS_BASE,
        Content: {
            ...ep(DOCUMENTS, '/:appId/documents/:documentId/content', 'GET'),
            format: (appId, documentId) => `${DOCUMENTS}/${pp(appId)}/documents/${pp(documentId)}/content`,
        },
    },
    Agents: {
        PATH: '',
        LicenseInfoGet: {
            ...ep(BASE, '/agent-license-info/:agentId', 'GET'),
            format: (agentId) => `${BASE}/agent-license-info/${pp(agentId)}`,
        },
        LicenseStatesGet: {
            ...ep(BASE, '/public/agent-license-states/:agentId', 'GET'),
            format: (agentId) => `${BASE}/public/agent-license-states/${pp(agentId)}`,
        },
    },
    Partner: {
        PATH: PARTNER_BASE,
        FinancialInstitutions: {
            ...ep(PARTNER, '/financial-institutions/:routingNumber', 'GET'),
            format: (routingNumber) => `${PARTNER}/financial-institutions/${pp(routingNumber)}`,
        },
        Metadata: {
            ...ep(PARTNER, '/metadata/:partnercode', 'GET'),
            format: (partnercode) => `${PARTNER}/metadata/${pp(partnercode)}`,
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
            format: (sessionId) => `${VOICE_SIGNATURE}/${pp(sessionId)}`,
        },
        Status: ep(BASE, '/voice-status/', 'GET'),
    },
};
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default Paths;
