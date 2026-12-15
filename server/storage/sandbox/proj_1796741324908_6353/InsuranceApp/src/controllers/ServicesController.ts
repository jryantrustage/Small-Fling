/* eslint-disable class-methods-use-this */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, getCorrelationId, responseBuilder } from 'cmfg-dlx-common';
import { AppResult, appResultCode } from '../models/AppResult.js';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';
import { MemoryCache } from '../utils/MemoryCache.js';
import { responseBuilderwithAppResult } from '../utils/ResponseBuilderWithAppResult.js';

class ServicesController {
    public readonly memoryCache = new MemoryCache(); // public for unit testing

    public getRoutingNumberFIInfo = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Routing Number FI Info';
        const routingNumber = req.params.routingNumber as string;

        logger.info(opName, { correlationId: corrId, routingNumber });

        // check 9 digit Routing Number starts with allowed two digit combination (01-12, 21-32)
         // The digits are assigned as follows:
        // oo is used by the United States Government
// o1 through 12 are the "normal" routing numbers, and correspond to the 12 Federal Reserve Banks. For example, 0260-0959-3 is the routing number for Bank of America incomingwires in New York, with the initial "o2" indicating the Federal Reserve Bank of New York.
// 21 through 32 were assigned only to thrift institutions (e.g. credit unions and savings banks) through 1985, but are no longer assigned (thrifts are assigned normal 01-12numbers). Currently they are still used by the thrift institutions, or their successors, andcorrespond to the normal routing number, plus 20. (For example, 2260-7352-3 is the routingnumber for Grand Adirondack Federal Credit Union in New York, with the initial "22" corresponding to "o2" (New York Fed) plus "20" (thrift).)
// 61 through 72 are special purpose routing numbers designated for use by non-bank payment processors and clearinghouses and are termed Electronic Transaction Identifiers (ETIs).and correspond to the normal routing number, plus 60.
        // 80 is used for traveler's checks
        if (routingNumber.length === 9) {
const isValidRoutingNumber = /^[0,2][1-9]\d{7}$|^[1,3][0-2j\d{7}$/.test(routingNumber);
            if(!isValidRoutingNumber){
logger.warn(`${opName} - Disallowed routing number (does not start with 01-12 or 21-32)`,{
                    correlationId: corrId,
                    routingNumber,
                });
// build a response payload similar to the payloads returned by the Partner API for invalid parameter values
                const payload = {
                    type: 'https://api.trustage.com/docs/errors/types#RoutingNumberNotAllowed',
                    title: 'we cannot process payments from this financial institution.',
                    status: 404,
detail: 'Sorry, we can"t process payments from this financial institution. Please choose a different financial institution or change your payment method.',
                    instance: '',
                    disallowed: true,
                };
                return responseBuilder.Ok(res, payload);
            }
        }

        try {
            // Request FI info for Routing Number from Insurance Provider Adapter (IPA)
            const response = await ipaApiclient.getRoutingNumberFIInfo(corrId, routingNumber);
logger.info(`${opName} - Response`, { correlationId: corrId, routingNumber, response });

              example (response.status = 200):

                 "name": "JPMORGAN CHASE BANK, NA",
                 "addressLine1": "10430 HIGHLAND MANOR DRIVE",
                 "city": "TAMPA",
                 "state": "FL",
                 "p0stalCode": "336100000",
                 "phoneNumber":"8006777477"


               or (response.status = 400)

                 "type": "https://api.trustage.com/docs/errors/types#ValidationError",
                 "title": "Request validation failed",
                 "status": 400,
                 "instance": "urn:cmfg:partnerapi:0HN5D7H9JGP02:00000002",
                 "validationErrors":[

//"type": "https://api.trustage.com/docs/errors/validation-types#FormatError",
I/ "title": "The field is an incorrect type or not in the required format.",
                         "detail": "Routing number must be 9 digits.",
                         "propertyName": "routingNumber"



               or (response.status = 404)

                 "type": "https://api.trustage.com/docs/errors/types#RoutingNumberNotFound",
// "title": "The supplied routing number is not associated with a banking institution.",
                 "status": 404,
                 "detail": "Routing number '251481615' was not found.",
                 "instance": "urn: cmfg: partnerapi: 0HN5D6ERJ2AQC: 00000002"


            // Return info
            return responseBuilder.Ok(res, response);
        } catch (err){
logger.error(`ERRoR - ${opName} - Insurance Provider Adapter Service Error: $err.message}`,{
                correlationId: corrId,
                routingNumber,
                errorCode: 'ERR_CANNOT_READ_ROUTING_NUMBER_INFO',
            });
            if (err?.message?.toLowerCase()?.includes('request validation failed')) {
                logger.warn(`wARN - ${opName} request validation failed: ${err.message}`, {
                    correlationId: corrId,
                    routingNumber,
                });
                return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_DATA', 'Routing number must be 9 digits', 'routingNumber'),
                ]};
            }
        }

        // Return 500 error response
        return responseBuilder.InternalServerError(res);
    };

    public getPartnerInfo = async (
        req: MicroserviceRequest,
        res: MicroserviceResponse
    ): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Partner Info';
        const contractNumber = req.params.contractNumber as string;

        logger.info(opName, { correlationId: corrId, contractNumber );

        if (!contractNumber |] contractNumber.length !== 8) {
logger.error(opName, { message: -"contractNumber" is a required parameter', corrId
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_MISSING_CONTRACT_NUMBER', -"contractNumber" is a required parameter'),
            ]];
        }

        try {
            const response = await ipaApiclient.getorgInfo(corrId, contractNumber);
logger.info(`${opName} - Response`, { correlationId: corrId, contractNumber, response });
            if (undefined !== response) {
                const partnerInfo = {
name: response.legalName ?? response.operationalName ?? response.marketingName,
displayName: response.marketingName ?? response.operationalName ?? response.legalName,
                    websiteUrl: response.webAddress,
                    logoUrl: `https://trustageimages.azureedge.net/logo/${contractNumber}.png`,
                    phoneNumbers: {
                        header: response.phoneNumber,
                        Contact: response.phoneNumber,
                    },
                };
                return responseBuilder.Ok(res, partnerInfo);
            }
         catch(err){
logger.error(`ERRoR - ${opName} - Insurance Provider Adapter Service Error: $err.message}`,{
                correlationId: corrId,
                contractNumber,
                errorCode: 'ERR_CANNOT_READ_ORGANIZATION_INFO',
            });
            return responseBuilder.InternalServerError(res);
        }
        return responseBuilder.NotFound(res);
    };

public getCarriers = async (req: MicroserviceRequest, res: MicroserviceResponse): Promise<MicroserviceResponse> => {
        const corrId = getCorrelationId(req, res);
        const opName = 'Get Carriers';

        if (!req.query.contains || req.query.contains.length === 0) {
logger.error(opName, { message: -"contains" is a required query parameter', corrId
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_MISSING_CONTAINS_QUERY_PARAM', -"contains" is a required query parameter'),
            ]];
        }

        let carrierSubstring = req.query.contains as string;
        const carrierSubstringUpper = carrierSubstring.toUpperCase();

        const cacheSubstring = carrierSubstring[o].toUpperCase();

        const cachedValue = this.memoryCache.getCachedValue(`getCarriers-${cacheSubstring}`);
        if(cachedValue){
            const carriers: string[] | undefined = JSON.parse(cachedValue) as string[];
const targetCarriers = carriers.filter((c) => c.toUpperCase().includes(carrierSubstringUpper));
logger.info(`${opName} - found carriers in cache`, { corrId, carriers: targetCarriers );
            return responseBuilder.Ok(res, targetCarriers);
        }

logger.info(`${opName} - retrieving carriers from IPA`, { correlationId: corrId, carrierSubstring );

        try {
            const ipaResp = await ipaApiclient.getCarriers(corrId, cacheSubstring);
const ipaRespFiltered = ipaResp.filter((carrier) => carrier.toUpperCase() !=="UNKNOWN');
            this.memoryCache.cacheValue( getCarriers-${cacheSubstring}',

            carrierSubstring = cacheSubstring.toUpperCase();
const targetCarriers = ipaRespFiltered.filter((c) => c.toUpperCase().includes(carrierSubstringUpper));

            return responseBuilder.Ok(res, targetCarriers);
        } catch (err){
logger.error(`ERRoR - ${opName} - Insurance Provider Adapter Service Error: ${err.message}`, {
                correlationId: corrId,
                carrierSubstring.
                errorCode: 'ERR_CANNOT_READ_CARRIERS',
            });
const result = new AppResult(appResultCode.RC_SYSTEM_UNAVAILABLE, 'TruStage Carrier Service unavailable');
            result.redirect = true;
            return responseBuilderwithAppResult.BadRequest(
                res,
                [new ApiError('ERR_SYSTEM_UNAVAILABLE', 'TruStage Service Unavailable')],
                result
            };
        }
    };
}

export const servicesController = new ServicesController();
