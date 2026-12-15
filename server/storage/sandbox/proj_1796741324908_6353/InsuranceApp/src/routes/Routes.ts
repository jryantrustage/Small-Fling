import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import {
    controllerAsyncExceptionwrapper,
    EventHubServiceCheck,
    HealthService,
    ResourceHealth,
    SqlServiceCheck,
    validationService,
} from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import express from 'express';
import { tokenController } from '../controllers/TokenController.js';
import { infoController } from '../controllers/InfoController.js'
import { encryptNavigationRequestDataValues } from '../utils/Encryptionutils.js';
import { insuranceUpdateBodyValidator } from '../validators/InsuranceUpdateBodyValidator.js';
import * as directToConsumerController from '../controllers/DirectToConsumerController.js';
import * as externalController from '../controllers/ExternalController.js';
import { insuranceAppIdParamValidator, redirectIdParamValidator } from'../validators/InsuranceIdParamValidator.js';
import { servicesController } from '../controllers/ServicesController.js';
import { paymentsController } from '../controllers/PaymentsController.js';
import * as documentsController from '../controllers/DocumentsController.js';
import * as voiceController from '../controllers/VoiceController.js';
import { agentAppController } from '../controllers/AgentAppController.js';

const router = express.Router();

router.get('/v1/info', (reg: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
    controllerAsyncExceptionwrapper.wrap(req, res, next, infoController.getInfo)
];

router.get('/v1/live', async (req, res) => {
    res.send('Healthy');
});

router.get('/v1/health', async (req, res) => {
    const healthService = new HealthService([
        new SqlServiceCheck(),
        new EventHubServiceCheck(
            connectionString: process.env.EH_ENTITY_STATE_ENDPOINT,
            eventHubName: process.env.EH_ENTITY_STATE_NAME,
        }],
    ]};
    const healthResults = await healthService.getHealth();
res.status(healthResults.status === ResourceHealth.Unhealthy ? 503 : 200).send(healthResults.status);
});

//**************************************************************************************
// Refresh access token (public)
// - creates a new access_token and refresh_token when an existing access_token expires
  - public endPoint; does not require a valid access_token
//**************************************************************************************
router.post('/v1/public/token/refresh', (req: MicroserviceRequest, res: MicroserviceResponse,next: NextFunction) =>
    controllerAsyncExceptionwrapper.wrap(req, res, next, tokenController.refreshAccessToken)
];

//**************************************************************************************
// Agent-Assisted (AA) product application routes (for authenticated agent users)
//**************************************************************************************

// Resume (get first segment of) a newly created agent-assisted product application using'redirectId', to begin data collection
  - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CoRRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/started-insurance-applications/:redirectId',
    redirectIdParamValidator.validate(),
    validationService.processValidationResult,
    (reg: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(req, res, next, agentAppController.getAgentApp)
];

// Read the current segment of an agent-assisted product application with 'insuranceAppId', tocontinue data collection
// - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-applications/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(req, res, next, agentAppController.getAgentApp)
];

// Update the product application data for an agent-assisted product application with
// - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
   - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.put(
    '/v1/agent/insurance-application-data/:insuranceAppId',
    encryptNavigationRequestDataValues,
    insuranceAppIdParamValidator.validate(),
    insuranceUpdateBodyValidator.validate,
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.updateAgentApp)
];

// Read the quote attached to an agent-assisted product application with 'insuranceAppId'
  / - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CoRRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-application-quote/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.getAgentAppQuote)
];

// Read the content of Document(s) with 'documentId' attached to an agent-assisted productapplication with 'appId'
   - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CoRRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/applications/:insuranceAppId/documents/:documentId/content',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.getAgentAppDocument)
];

// Submit an agent-assisted product application with 'insuranceAppId' to CASv2 for decisioningand processing
  - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CoRRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.post(
    '/v1/agent/insurance-application-submissions/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(req, res, next, agentAppController.submitAgentApp)
];

// Cancel an in-progress (not submitted) agent-assisted product application with'insuranceAppId'
// - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CORRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.post(
    '/v1/agent/insurance-application-cancel/:insuranceAppId'
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.cancelAgentApp)
];

// Read the "summary" information for an agent-assisted product application with'insuranceAppId'
   - requires a JwT (in PRoD environments, enforced by APIM gateway policy)
// - requires X-API-KEY (for APIM gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - optional X-CoRRELATION-ID header for request tracing in Application Insights logs
// - accepts optional ?agent=nnnnn&org=nnnnnnnn query parameters in non-prod environmentsrepresenting the agent ID/Number and organization/partner contract number
// Error Responses: 400, 401, 403, 404
router.get(
    '/v1/agent/insurance-application-summaries/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.getAgentAppSummary)
];

// Get credit card payment iframe
// - agent because we want to require a JwT
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
router.get(
    '/v1/agent/card-payment-url/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.getAgentCreditCardIframe)
];

// Get credit card payment details
// - agent because we want to require a JwT
router.get(
    '/v1/agent/card-payment-metadata/:insuranceAppId/:uID',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, agentAppController.getAgentCreditCardPaymentDetails)
];

//**************************************************************************************
// Product application routes (for Direct-To-Consumer, non-authenticated users)
//**************************************************************************************

// Start an insurance application
// - ext so APIM gateway requires a bearer token
// - requires X-API-KEY (for gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/ext/start-insurance-application',
    (reg: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, externalController.startInsuranceApplication)
];

// Get application status and redirect URL by External_Application_ID (single)
  - Locked down under /ext path (requires bearer token via APIM)
   - requires X-API-KEY (for gateway)
   - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - Does NOT require X-SESSION-ID header
// - Returns: { applicationId, url }
// Error Responses: 404 (not found or expired), 5o0o (error)
router.get(
    '/v1/ext/external-insurance-applications/:externalAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(req, res, next, externalController.getApplicationstatusByExternalId)
];

// Get application statuses by External_Application_IDs (batch)
// - Locked down under /ext path (requires bearer token via APIM)
   - requires X-API-KEY (for gateway)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
// - expects POST body with { applicationIds: [id1, id2, ...] }
I/ - Returns: [{ applicationId, url }, ...]
router.post(
    '/v1/ext/external-insurance-applications',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(req, res, next, externalController.getApplicationstatusesByExternalIds)
];

// Read a specific insurance application
I/ - public because it does not require a JwT
  / - requires X-API-KEY (for gateway)
// - requires X-SEssION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-applications/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.getInsuranceAppCurrentstate)
];

// Read attached quote for a specific insurance application
  - pubic because it does not require a JwT
   - requires X-API-KEY (for gateway)
   - requires X-SEsSIoN-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-application-quote/:insuranceAppId'
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.getInsuranceAppQuote)
];

// Resume an insurance application, using a valid redirect ID
I/ - pubic because it does not require a JwT
// - requires X-API-KEY (for gateway)
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/started-insurance-applications/:redirectId',
    redirectIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.getInsuranceAppCurrentstate)
];

// Read "summary" information for a specific insurance application
// - pubic because it does not require a JwT
// - requires X-API-KEY (for gateway)
// - requires X-SEssIoN-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.get(
    '/v1/public/insurance-application-summaries/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.getInsuranceAppSummary)
];

// Update data for an insurance application
I/ - pubic because it does not require a JwT
   - requires X-API-KEY (for gateway)
// - requires X-SEssIoN-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.put(
    '/v1/public/insurance-application-data/:insuranceAppId',
    encryptNavigationRequestDataValues,
    insuranceAppIdParamValidator.validate(),
    insuranceUpdateBodyValidator.validate,
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.handleNavigationRequest)
];

// Submit an insurance application for processing
I/ - pubic because it does not require a JwT
   - requires X-API-KEY (for gateway)
// - requires X-SEssIoN-ID (for insuranceAppId specified)
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/public/insurance-application-submissions/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, directToConsumerController.submitInsuranceApplication)
];

// Cancel an in-Progress (not submitted) insurance application
I/ - pubic because it does not require a JwT
  - requires X-API-KEY (for gateway)
// - requires X-SEssION-ID (for insuranceAppId specified)
// - optional X-TENANT-ID (if not TruStage, to determine db schema)
router.post(
    '/v1/public/insurance-application-cancel/:insuranceAppId',
    insuranceAppIdParamValidator.validate(),
    validationService.processValidationResult,
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(req, res, next, directToConsumerController.cancelInsuranceApplication)
];

// Get Routing Number Financial Institution Information
I/ - pubic because it does not require a JwT
router.get(
    '/v1/public/financial-institutions/:routingNumber',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, servicesController.getRoutingNumberFIInfo)
];

// Get Partner Information for branding
// - public because it does not require a JwT
router.get(
    '/v1/public/partner-info/:contractNumber',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
        controllerAsyncExceptionwrapper.wrap(req, res, next, servicesController.getPartnerInfo)
];

// Get Carriers for provider search
I/ - public because it does not require a JwT
router.get('/v1/public/carriers', (req: MicroserviceRequest, res: MicroserviceResponse, next:NextFunction) =>
    controllerAsyncExceptionwrapper.wrap(req, res, next, servicesController.getCarriers)
];

// Get credit card payment iframe
I/ - public because it does not require a JwT
// - requires X-CAPTCHA-TOKEN (for recaptcha validation)
router.get(
    '/v1/public/card-payment-url/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(req, res, next, paymentsController.getPublicCreditCardIFrame)
];

// Get credit card payment details
I/ - public because it does not require a JwT
router.get(
    '/v1/public/card-payment-metadata/:insuranceAppId/:uID',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(req, res, next, paymentsController.getPublicCreditCardPaymentDetails)
];

// Read Application Document Content
router.get(
    '/v1/public/applications/:appId/documents/:documentId/content',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, documentsController.getDocumentContents)
];

// Update Voice Signature information
router.post('/v1/ext/voice', (req: MicroserviceRequest, res: MicroserviceResponse, next:NextFunction) =>
    controllerAsyncExceptionwrapper.wrap(req, res, next, voiceController.updateVoiceCallback)
];

// Get current voice signature event status
router.get(
    '/v1/agent/voice/:insuranceAppId',
    (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction) =>
controllerAsyncExceptionwrapper.wrap(reg, res, next, voiceController.getCurrentVoiceEvent)
];

export default router;
