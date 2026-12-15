/* eslint-disable class-methods-use-this */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import { getRequestContext } from '../utils/AgentApputils.js';
import { AppExperience } from '../models/AppExperience.js';
import * as applicationorchestrator from '../orchestrators/Applicationorchestrator.js';
import * as documentorchestrator from '../orchestrators/Documentorchestrator.js';
import * as paymentorchestrator from '../orchestrators/Paymentorchestrator.js';

/**
* AgentAppController is responsible for handling requests related to agent-assisted productapplications.
*/
class AgentAppController {
    /**
     * Get/Resume an agent-assisted product application for a specified 'insuranceAppId'.
* - similar to DTC methods: GET /v1/public/insurance-applications/:insuranceAppId and GET/v1/public/started-insurance-applications/:redirectId'
         - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
        - optional X-CoRRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
* Returns: first (or next) segment of the product application, to present to the user fordata collection, based on what segments have already been completed/presented.
     * Error Responses:
      * - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
       - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
      - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
public getAgentApp = async (req: MicroserviceRequest, res: MicroserviceResponse): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId, redirectId  = req.params;
        logData.insuranceAppId = insuranceAppId;
        logData.redirectId = redirectId;
        logger.info('READ Agent-Assisted product application', { ...logData );

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - getAgentApp - Tenant not found for specified X-TENANT-ID', {...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
        // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - getAgentApp - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' );
        }

        try
              / read an agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await applicationorchestrator.readInsuranceApp(
                req,
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentApp',
                logData
            };
        catch(err){
            logger.error('ERRoR - reading Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                   logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
* Update an agent-assisted product application (and navigate to the next segment) for aspecified 'insuranceAppId'.
       - similar to DTc method: PUT /v1/public/insurance-application-data/:insuranceAppId
       - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
        - optional X-CORRELATIoN-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
* Returns: the next segment of the product application, to present to the user for datacollection, based on what segments have already been completed/presented.
     * Error Responses:
* - 400 Bad Request if an invalid X-TENANT-ID header was specified or missing/invalid request body parameters
       - 401 Unauthorized if agent not known
     * - 403 Forbidden if the product application for the specified 'insuranceAppId' is not an
        - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public updateAgentApp = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('UPDATE Agent-Assisted product application', { ...logData );

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - updateAgentApp - Tenant not found for specified X-TENANT-ID', {...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
        // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - updateAgentApp - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
             // update the agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await applicationorchestrator.updateInsuranceApp(
                req,
                res,
                AppExperience.AGENT_ASSISTED,
                'updateAgentApp',
                logData
            };
        catch(err)
            logger.error('ERRoR - updating Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                  .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
* Get the Quote attached to an agent-assisted product application for a specified'insuranceAppId'.
     * - similar to DTc method: GET /v1/public/insurance-application-quote/:insuranceAppId
       - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
     * - optional X-CoRRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
* Returns: the Quote attached to the agent-assisted product application for the specified'insuranceAppId'
     * Error Responses:
      - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
       - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
         - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public getAgentAppQuote = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('GET Quote from Agent-Assisted product application', { ...logData );

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - getAgentAppQuote - Tenant not found for specified X-TENANT-ID', ...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
         // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - getAgentAppQuote - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
            // read the quote attached to an agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await applicationorchestrator.readInsuranceAppQuote(
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentAppQuote',
                logData
            };
         } catch(err){
            logger.error('ERRoR - reading Quote from Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                   .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
* Get the contents of a document attached to an agent-assisted product application for aspecified 'insuranceAppId' and 'documentId'.
* - similar to DTC method: GET/v1/public/applications/:appId/documents/:documentId/content
        - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
       - optional X-CORRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
* Returns: the contents of the document attached to the agent-assisted product applicationfor the specified 'insuranceAppId' and 'documentId'
     * Error Responses:
       - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
     * - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
* - 404 Not Found if product application for the specified 'insuranceAppId' not found, orthe document for the specified 'documentId' not found
     */
    public getAgentAppDocument = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId, documentId  = req.params;
        logData.insuranceAppId = insuranceAppId;
        logData.documentId = documentId;
        logger.info('GET Document from Agent-Assisted product application', { ...logData }):

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - getAgentAppDocument - Tenant not found for specified X-TENANT-ID', { ...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
         // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - getAgentAppDocument - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
            // read the contents of a document attached to an agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await documentorchestrator.readDocumentContents(
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentAppDocument',
                logData
            };
         catch(err){
            logger.error('ERRoR - reading Document from Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                   .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
     * Submit an agent-assisted product application for a specified 'insuranceAppId'.
* - similar to DTC method: POST /v1/public/insurance-application-submissions/:insuranceAppId
       - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
     * - optional X-CoRRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
     * Returns:
     * Error Responses:
      - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
      - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
        - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public submitAgentApp = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('suBMIT Agent-Assisted product application', { ...logData });

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - submitAgentApp - Tenant not found for specified X-TENANT-ID', {...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
        // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - submitAgentApp - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
             // submit an agent-assisted application to CASv2
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
                 or if application is an AA application but dfi.StartAppPartnerContractNumber
            return await applicationorchestrator.submitInsuranceApp(
                req,
                res,
                AppExperience.AGENT_ASSISTED,
                'submitAgentApp',
                logData
            };
        catch(err)
            logger.error('ERRoR - submitting Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                   .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
* Cancel an in-progress (not submitted) agent-assisted product application for a specified'insuranceAppId'.
        - similar to DTc method: POST /v1/public/insurance-application-cancel/:insuranceAppId
       - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
       - optional X-CORRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
     * Returns:
     * Error Responses:
       - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
     * - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
      * - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public cancelAgentApp = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('CANCEL Agent-Assisted product application', { ...logData });

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - cancelAgentApp - Tenant not found for specified X-TENANT-ID', {...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
         // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - cancelAgentApp - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
              / cancel an agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await applicationorchestrator.cancelInsuranceApp(
                req.
                res,
                AppExperience.AGENT_ASSISTED,
                'cancelAgentApp',
                logData
            };
        } catch (err){
            logger.error('ERRoR - cancelling Agent-Assisted product application', {
                error: err,
                errorMsg: err.message,
                   .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
* Get summary information for an agent-assisted product application for a specified'insuranceAppId'.
         - similar to DTc method: GET /v1/public/insurance-application-summaries/:insuranceAppId'
        - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
        - optional X-CORRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
* Returns: summary information for the agent-assisted product application for the specified 'insuranceAppId', such as current state/status and any other relevant summaryinformation to be displayed in an application dashboard or list view.
     * Error Responses:
       - 400 Bad Request if an invalid X-TENANT-ID header was specified (i.e. tenant not found)
      - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
        - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public getAgentAppSummary = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('GET Summary of Agent-Assisted product application', { ...logData });

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - getAgentAppSummary - Tenant not found for specified X-TENANT-ID', { ...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
         // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - getAgentAppSummary - Agent not known', { ...logData });
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
            // read the summary of an agent-assisted application
// - returns a 403 (Forbidden) response if application is a DTc application with a session ID,
//  or if application is an AA application but dfi.StartAppPartnerContractNumber does not match org contract number
            return await applicationorchestrator.readInsuranceAppSummary(
                req,
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentAppSummary',
                logData
            };
        } catch(err){
            logger.error('ERRoR - getting summary of Agent-Assisted product application',
                error: err,
                errorMsg: err.message,
                   logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
     * Retrieve a payment iframe URL for an agent-assisted product application
     * for a specified 'insuranceAppId'.
       - similar to DTC method: GET /v1/public/card-payment-url/:insuranceAppId
        - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
       - optional X-CORRELATION-ID header used for request tracing in Application Insights logs
        - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod
     * Returns: an internal iframe for entering credit card information.
     * Error Responses:
- 400 Bad Request if an invalid X-TENANT-ID header was specified or missing/invalid request body parameters
       - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
        - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public getAgentCreditCardIframe = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('Retrieve Agent-Assisted payment Iframe URL', { ...logData });

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('wARN - getAgentCreditCardIframe - Tenant not found for specified X-TENANT-ID', { ...logData });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' ^);
        }
          / return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('WARN - getAgentCreditCardIframe - Agent not known', { ...logData );
            return res.status(401).json({ error: 'Unauthorized: Agent not known' });
        }

        try {
            return await paymentorchestrator.getCreditCardPaymentIframe(
                req,
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentCreditCardIframe',
                logData
            };
        } catch(err){
            logger.error('ERRoR - retrieving Agent-Assisted payment Iframe URL', {
                error: err,
                errorMsg: err.message,
                   logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };

    /**
     * Retrieve the payment details for an agent-assisted product application
     * for a specified 'insuranceAppId'.
       - similar to DTC method: GET /v1/public/card-payment-metadata/:insuranceAppId/:uID
       - requires an X-API-KEY header (required and checked by APIM gateway)
* - optional X-TENANT-ID header used for optional Tenant ID or Contract Number (uses Trustage if not provided)
        - optional X-CORRELATION-ID header used for request tracing in Application Insights logs
* - accepts an optional 'agent' and 'org' (?agent=nnnnn&org=nnnnnnnn) in non-prod environments, used if JwT not provided, to determine agent and partner organization contractnumber
     * Returns: the details of a processed credit card payment configuration.
     * Error Responses:
* - 400 Bad Request if an invalid X-TENANT-ID header was specified or missing/invalid request body parameters
     * - 401 Unauthorized if agent not known
* - 403 Forbidden if the product application for the specified 'insuranceAppId' is not anagent-assisted application
        - 404 Not Found if product application for the specified 'insuranceAppId' not found
     */
    public getAgentCreditCardPaymentDetails = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const logData: LogData = await getRequestContext(req, res);
        const { insuranceAppId } = req.params;
        logData.insuranceAppId = insuranceAppId;
        logger.info('Retrieve Agent-Assisted payment details', { ...logData });

        // return 400 if tenant was specified and not found
        if (!logData.tenantId){
logger.warn('WARN - getAgentCreditCardPaymentDetails - Tenant not found for specified X-TENANT-ID', {
                   .logData,
            });
            return res.status(400).json({ error: 'Bad Request: Tenant not found' });
        }
        // return 401 Unauthorized if agent not known
        if (!logData?.agentId){
            logger.warn('wARN - getAgentCreditCardPaymentDetails - Agent not known', {
            return res.status(401).json({ error: 'Unauthorized: Agent not known' );
        }

        try {
            return await paymentorchestrator.getCreditCardPaymentDetails(
                reg.
                res,
                AppExperience.AGENT_ASSISTED,
                 'getAgentCreditCardPaymentDetails',
                logData
            };
         } catch(err){
            logger.error('ERRoR - retrieving Agent-Assisted payment details', {
                error: err,
                errorMsg: err.message,
                   .logData,
            });
        }
        return responseBuilder.InternalServerError(res);
    };
}