/* eslint-disable class-methods-use-this, no-param-reassign */
import type { MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
import moment from 'moment';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { dlxUSPSApiclient } from '../utils/DlxUSPSApiclient.js';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';
import { dlxEncryptionApiclient } from '../utils/DlxEncryptionApiclient.js';
import { parseDollarstring } from '../utils/Formatters.js';
import { insuranceApputils } from '../utils/InsuranceApputils.js';
import * as riderutils from '../utils/riders/Riderutils.js';
import { isFrequencyEqual } from '../utils/Billingutility.js';
import {
    ADB_RIDER_MAX_COVERAGE_MULTIPLIER,
    ADB_RIDER_MIN_COVERAGE,
    RIDER_PRODUCT_CODE_ADB,
} from '../utils/Constants.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import { insuranceSegmentRepo } from '../repositories/InsuranceSegmentRepo.js';
import type { RequestContext } from '../utils/RequestContext.js';

class InsuranceAppService {
    I/ called to determine if an ssN is considered valid.
    // returns undefined if ssN is valid, otherwise text explaining why invalid
    public isValidssN(ssn: string | undefined): string | undefined {
const ssnDigits = ssn?.replace('-', '')?.replace('-', '')?.trim(); // strip two dashesif included and trim any whitespace

        if (undefined === ssnDigits || ssnDigits.length === 0) {
            // missing or empty SsN field
            return 'Missing or empty ssN.';
        }

        if (ssnDigits.length !== 9 ll /^\d+$/.test(ssnDigits) === false) {
            // verify 9 digits
            return 'Invalid ssN is not 9 digits.';
        }

        if (ssnDigits.startsWith('g')) {
            // verify first digit not 9
            return 'Invalid ssN starts with a 9.';
        }

        if (ssnDigits === 123456789'){
            // verify is not 123456789
            return 'Invalid ssN sequential digits 1-9.';
        }

        if (ssnDigits.startsWith('666')) {
            // verify Area segment (first 3 digits) is not 666
            return 'Invalid ssN with Area segment 666.';
        }

        if (ssnDigits.startsWith('ooo')) {
            // verify Area segment (first 3 digits) is not 000
            return 'Invalid ssN with Area segment oo0.';
        }

        if (ssnDigits.slice(3, 5) === '00') {
            // verify Group segment (4th & 5th digits) is not o0
            return 'Invalid ssN with Group segment oo.';
        }

        if (ssnDigits.endsWith('oooo')){
            // verify Serial segment (6th - 9th digits) is not 0000
            return 'Invalid ssN with Serial segment oooo.';
        }

// I1 matches the first capture group, so the pattern matches whether that first digitis repeated for the entire string.
        if (/^(\d)\1*$/.test(ssnDigits)) {
            // verify all digits are not the same value
            return 'Invalid ssN with single repeating digit.';
        }

        return undefined; // no message for valid ssN
    }

// called to determine if first line of an address is considered valid (at least 1 alphaand 1 numeric character).
    // returns undefined if Address Line is valid, otherwise text explaining why invalid
    public isValidAddressFirstLine(addrLine: string | undefined): string | undefined {
        const addr = addrLine?.trim(); // trim any whitespace

        if (undefined === addr || addr.length === 0) {
            // missing or empty address line field
            return 'Missing or empty Address Line 1.';
        }

        if ((/\d/.test(addr) !== true |l /[a-z]/i.test(addr) !== true) {
return 'Address Line 1 requires both at least 1 alphabetic character and 1 numeric character.';
        }

        return undefined; // no message for valid Address Line
    }

// called to determine if an address line of an address is limited to only the allowedcharacters,
    //  alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens.
    // returns undefined if Address Line is valid, otherwise text explaining why invalid
    public isAllowedAddressCharacters(addrLine: string | undefined): string | undefined {
        const addr = addrLine?.trim(); // trim any whitespace

        if (undefined !== addr && addr.length > 0) {
// test if addr contains one or more (+$s) char (^) not [a-Z, A-Z, O-9, " ", apostrophe, "#",",","/","_"], is not true
            // eslint-disable-next-line no-useless-escape
            if (/^[a-zA-Z0-9 "#.\/\-]+$/.test(addr) === false) {
                return 'Address Line contains invalid characters.';
            }
        }
        return undefined; // no message for valid Address Line
    }

    public isAllowedAccountCharacters(acctNo: string | undefined): string | undefined {
        const acct = acctNo?.trim(); // trim any whitespace

        if (undefined !== acct && acct.length > 0) {
// test if acct contains one or more (+$) char (^) not [a-Z, A-Z, O-9, "_"], is not true
            // eslint-disable-next-line no-useless-escape
            if (/^[a-zA-Z0-9\-]+$/.test(acct) === false) {
                return 'Account Number may only contain digits, letters, and dashes.';
            }
const alphaNumAcctNo = acct.replace(/[^o-9a-z]/gi, ''); // strip all non-alphanumeric characters from account number, if any
            if ((alphaNumAcctNo.length < 4 || alphaNumAcctNo.length > 17) {
                return 'Account Number must be 4-17 characters.';
            }
            if (/^(0)\1+$/.test(alphaNumAcctNo)) {
                // test if all chars are "o"
                return "Account Number cannot be all o's.";
            }
        }
        return undefined; // no message for valid Account Number
    }

     // called to determine if phone number is valid (all digits are not the same value).
    // returns undefined if phone number appears valid, otherwise text explaining why invalid
    public isValidPhoneNumber(phoneNumber: string I I undefined): string | undefined {
        let phoneNum = phoneNumber?.trim();

        if (undefined !== phoneNum && phoneNum.length > 0) {
// test if number contains one or more (+$) char (^) not O-9, " ", ",", "_","(", ")", is not true
            if (/^[0-9 .()-]+$/.test(phoneNum) === false) {
                return 'Phone Number contains invalid characters.';
            }
phoneNum = phoneNumber.replace(/\D/g, ''); // strip all non-digits from phone number, if any
            if (/^(\d)\1+$/.test(phoneNum)) {
                // test if all chars are the same digit
                return 'Invalid Phone Number with all the same digits.';
            }
        }
        return undefined; // no message for valid Phone Number
    }

    public validateAppFields(
        opName: string.
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse | undefined {
        // validate ssn, if provided
        const ssn = requestBody?.applicant?.socialSecurityNumber;
        if (undefined !== ssn && ssn.length > 0) {
            const invalidSsnMsg = this.isValidssN(ssn);
            if (undefined !== invalidSsnMsg) {
logger.info('NoTE - Invalid SSN', { correlationId: corrId, message: invalidSsnMsg, opName });
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_SSN', invalidSsnMsg)J);
            }
        }

        // validate Applicant Address Line 1 if provided
        const applicantAddrLine1 = requestBody?.applicant?.address1;
        if (undefined !== applicantAddrLine1 && applicantAddrLine1.length > 0) {
            const invalidAppAddrLine1Msg = this.isValidAddressFirstLine(applicantAddrLine1);
            if (undefined !== invalidAppAddrLine1Msg) {
                logger.info('NoTE - Invalid Applicant Addr Line 1', {
                    correlationId: corrId,
                    message: invalidAppAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_FIRST_LINE'
                        invalidAppAddrLine1Msg,
                         'applicant.address1'
                    ],
                ]};
            }
        }

        // verify address lines only contain allowed characters
        if (undefined !== applicantAddrLine1 && applicantAddrLine1.length > 0) {
            const invalidAppAddrLine1Msg = this.isAllowedAddressCharacters(applicantAddrLine1);
            if (undefined !== invalidAppAddrLine1Msg) {
                logger.info('NoTE - Invalid Applicant Addr Line 1', {
                    correlationId: corrId,
                    message: invalidAppAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS',
                        invalidAppAddrLine1Msg,
                         'applicant.address1'
                    ],
                ]};
            }
        }
        const applicantAddrLine2 = requestBody?.applicant?.address2;
        if (undefined !== applicantAddrLine2 && applicantAddrLine2.length > 0) {
            const invalidAppAddrLine2Msg = this.isAllowedAddressCharacters(applicantAddrLine2);
            if (undefined !== invalidAppAddrLine2Msg) {
                logger.info('NoTE - Invalid Applicant Addr Line 2', {
                    correlationId: corrId,
                    message: invalidAppAddrLine2Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS',
                        invalidAppAddrLine2Msg,
                         'applicant.address2'
                    ],
                ]};
            }
        }

        // validate phone number
        const phoneNum = requestBody?.applicant?.phoneNumber;
        if (undefined !== phoneNum && phoneNum.length > 0) {
            const invalidPhoneMsg = this.isValidPhoneNumber(phoneNum);
            if (undefined !== invalidPhoneMsg) {
                logger.info('NoTE - Invalid Applicant Phone Number', {
                    correlationId: corrId,
                    message: invalidPhoneMsg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_APPLICANT_PHONE', invalidPhoneMsg, 'applicant.phoneNumber'),
                ]};
            }
        }

        // if an email address for the applicant was provided, verify it is valid
        const emailAddr = requestBody?.applicant?.emailAddress;
if (undefined !== emailAddr && emailAddr.length > 0 && !this.isValidEmail(emailAddr, corrId)){
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_EMAIL_ADDRESS', 'InValid Email Address', 'applicant.emailAddress'),
            ]];
        }

        // validate Secondary Addressee Address Line 1 if provided
        const secondaryAddrLine1 = requestBody?.secondaryAddressee?.address1;
        if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
const invalidSecondaryAddrLine1Msg = this.isValidAddressFirstLine(secondaryAddrLine1);
            if ((undefined !== invalidSecondaryAddrLine1Msg)) {
                logger.info('NoTE - Invalid Secondary Addressee Addr Line 1', {
                    correlationId: corrId,
                    message: invalidSecondaryAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_FIRST_LINE',
                        invalidSecondaryAddrLine1Msg,
                         'secondaryAddressee.address1'
                    ],
                ]};
            }
        }

        // verify Secondary Addressee address lines only contain allowed characters
        if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
            const invalidSecAddrLine1Msg = this.isAllowedAddressCharacters(secondaryAddrLine1);
            if (undefined !== invalidSecAddrLine1Msg) {
                logger.info('NoTE - Invalid Secondary Addressee Addr Line 1', {
                    correlationId: corrId,
                    message: invalidSecAddrLine1Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_CHARACTERS',
                        invalidSecAddrLine1Msg,
                         'secondaryAddressee.address1'
                    ],
                ]};
            }
        }
        const secondaryAddrLine2 = requestBody?.secondaryAddressee?.address2;
        if (undefined !== secondaryAddrLine2 && secondaryAddrLine2.length > 0) {
            const invalidAppAddrLine2Msg = this.isAllowedAddressCharacters(secondaryAddrLine2);
            if (undefined !== invalidAppAddrLine2Msg) {
                logger.info('NoTE - Invalid Secondary Addressee Addr Line 2', {
                    correlationId: corrId,
                    message: invalidAppAddrLine2Msg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_CHARACTERS',
                        invalidAppAddrLine2Msg,
                         'secondaryAddressee.address2'
                    ],
                ]};
            }
        }

        // validate Secondary Addressee phone number
        const secPhoneNum = requestBody?.secondaryAddressee?.phoneNumber;
        if (undefined !== secPhoneNum && secPhoneNum.length > ) {
            const invalidSecPhoneMsg = this.isValidPhoneNumber(secPhoneNum);
            if (undefined !== invalidSecPhoneMsg) {
                logger.info('NoTE - Invalid Secondary Addressee Phone Number',
                    correlationId: corrId,
                    message: invalidSecPhoneMsg,
                    opName,
                });
                return responseBuilder.BadRequest(res, [
                    new ApiError(
                         'ERR_INVALID_SECONDARY_ADDRESSEE_PHONE',
                        invalidSecPhoneMsg,
                         'secondaryAddressee.phoneNumber'
                    ],
                ]};
            }
        }

        return undefined;
    }

    public validateRiderFields(
        opName: string.
        corrId: string,
        requestBody: any,
        quote: any.
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse | undefined {
        // Validate Rider Coverages, if provided
        const riders = requestBody?.riders;
const coverage = requestBody?.coverageAmount || requestBody?.coverage || requestBody?.chosenQuote?.coverage;
        if (undefined !== riders) {
            for (let riderIdx = 0; riderIdx < riders.length; riderIdx++) {
                // if rider info is provided, non-empty rider productCode is required
                const riderProductCode = riders[riderIdx].productCode?.trim();
                if (undefined === riderProductCode || riderProductCode.length === O) {
                    logger.info('NoTE - Missing rider "productCode"', {
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INVALID_RIDER_PRODUCT_CODE',
                             'Missing rider "productCode".',
                             `riders[${riderIdx}].productCode`
                        ],
                    ]};
                }

                const riderQuote = riderUtils.findRiderQuote(quote, riderProductCode);
                if (undefined === riderQuote) {
                    logger.info('NoTE - Invalid rider "productCode"', {
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INVALID_RIDER_PRODUCT_CODE',
                             'Missing or Invalid rider "productCode".',
                             `riders[${riderIdx}].productCode`
                        ],
                    ]};
                }
                if (!riderQuote.isEligible){
logger.info(`NoTE - Ineligible for rider"${riders[riderIdx].productCode}"`,{
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INELIGIBLE_RIDER_PRODUCT_CODE',
                             `Ineligible rider "${riders[riderIdx].productCode}".`,
                             `riders[${riderIdx}].productCode`
                        ],
                    ]};
                }

                // if rider info is provided, non-empty rider name is required
                const riderName = riders[riderIdx].name?.trim();
                if (undefined === riderName || riderName.length === 0) {
                    logger.info('NoTE - Missing rider "name"', {
                        correlationId: corrId,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INVALID_RIDER_NAME',
                             `Missing rider "name" for "${riders[riderIdx].productCode}".`,
                             `riders[${riderIdx}].name`
                        ],
                    ]};
                }

                // if rider info is provided, non-empty integer coverage amount, is required
                const riderCoverage = riders[riderIdx].coverage;
if (undefined === riderCoverage || (undefined !== riderCoverage &&!Number.isInteger(riderCoverage))){
                    logger.info('NoTE - Missing or invalid rider "coverage" amount', {
                        correlationId: corrId,
                        riderCoverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INVALID_RIDER_COVERAGE',
'Missing or Invalid rider "coverage" amount of ${riderCoverage ??'???`} for "${riders[riderIdx].productCode}". Must be an integer value.`,
                             `riders[${riderIdx}].coverage`
                        ],
                    ]};
                }
                 I/ if rider info is provided, positive coverage amount, is required
                if (undefined !== riderCoverage && riderCoverage < ) {
                    logger.info('NoTE - Negative rider "coverage" amount', {
                        correlationId: corrId,
                        riderCoverage,
                        coverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_RIDER_COVERAGE_NEGATIVE',
`Rider "coverage" of ${riderCoverage} for"${riders[riderIdx].productCode}" must a positive integer value.`,
                             `riders[${riderIdx}].coverage`
                        ],
                    ]};
                }
// if rider info is provided, coverage amount must be greater than or equal to the minimum coverage amount for the rider
                const isAdb = riderProductCode.toLocaleUpperCase() === RIDER_PRODUCT_CODE_ADB;
const baseCoverageAmount = Number.isInteger(Number(coverage)) ? Number(coverage) : O;
                const riderMinCoverage = isAdb
                    ? Math.max(ADB_RIDER_MIN_COVERAGE, baseCoverageAmount)
                     : riderQuote?.minimumCoverageAmount;
if (undefined !== riderCoverage && undefined !== riderMinCoverage && riderCoverage < riderMinCoverage)
                    logger.info('NoTE - Rider "coverage" amount below minimum', {
                        correlationId: corrId,
                        riderCoverage,
                        riderMinCoverage,
                        coverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_RIDER_COVERAGE_BELOW_MINIMUM',
`Rider "coverage" of ${riderCoverage} for"${riders[riderIdx].productCode}" must be at least "${riderMinCoverage}".`,
                             `riders[${riderIdx}].coverage`
                        ],
                    ]};
                }
// if rider info is provided, coverage amount must be less than or equal to the maximum coverage amount for the rider
                const riderMaxCoverage =
                    isAdb && baseCoverageAmount > 0
                        ? baseCoverageAmount * ADB_RIDER_MAX_COVERAGE_MULTIPLIER
                         : riderQuote?.maximumCoverageAmount;
if (undefined !== riderCoverage && undefined !== riderMaxCoverage && riderCoverage > riderMaxCoverage) {
                    logger.info('NoTE - Rider "coverage" amount above maximum', {
                        correlationId: corrId,
                        riderCoverage,
                        riderMaxCoverage,
                        coverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_RIDER_COVERAGE_ABOVE_MAXIMUM',
`Rider "coverage" of ${riderCoverage} for"${riders[riderIdx].productCode}" must not be above "${riderMaxCoverage}".`,
                             `riders[${riderIdx}].coverage`
                        ],
                    ]};
                }

                // determine the monthly premium for the rider coverage amount specified
                let riderCoverageFound = false;
                let riderPremium: number | undefined;
                const frequency = (
                    requestBody?.billingFrequency ll
                    requestBody?.chosenPremium?.frequency I
                     'Monthly'
                ).toLocaleLowerCase();
                const riderCoverageoptions = riderutils.getRiderCoverageoptionsForClass(
                    riderQuote,
                    insuranceApputils.getUnderwritingClass(dataFieldsMap)
                };
                 I/ find the quote coverage option that matches the rider coverage amount
for (let coverageoptionIdx = 0; coverageoptionIdx < riderCoverageoptions?.length; coverageoptionIdx++) {
                    if(
                        riderCoverageOptions[coverageoptionIdx].coverage === undefined
                            ? isFrequencyEqual(
(riderCoverageOptions[coverageOptionIdx].billingFrequency ?? '').toLocaleLowerCase(),
                                  frequency
                               }
                              riderCoverage === riderCoverageOptions[coverageoptionIdx].coverage
                    ) {
                        // find the premium for the quote coverage option
                        const premiums =
                             riderCoverageOptions[coverageoptionIdx].premium ??
                             riderCoverageOptions[coverageoptionIdx].coveragePremiums;
                        for (let premiumIdx = 0; premiumIdx < premiums?.length; premiumIdx++) {
                            if(
                                premiums[premiumIdx].frequency === undefined
                                    ? riderCoverage === premiums[premiumIdx].coverage
                                     : isFrequencyEqual(
premiums[premiumIdx].frequency?.toLocaleLowerCase()??,
                                           frequency
                                       ]
                             } {
// save the premium amount for the quote coverage option that matches the rider coverage amount
riderPremium = premiums[premiumIdx].amount ?? premiums[premiumIdx].premium;
                                break;
                            }
                        }
                        riderCoverageFound = true;
                        break;
                    }
                }

                // if rider coverage amount was not found in the quote, return an error
                if (undefined !== riderCoverage && !riderCoverageFound) {
                    logger.info('NoTE - Rider "coverage" amount not in quote', {
                        correlationId: corrId,
                        riderCoverage,
                        coverage,
                        rider: riders[riderIdx].productCode,
                    });
                    return responseBuilder.BadRequest(res, [
                        new ApiError(
                             'ERR_INVALID_RIDER_COVERAGE_AMOUNT',
'Invalid rider "coverage" amount of ${riderCoverage ?? '???` for"${riders[riderIdx].productCode}".`,
                             `riders[${riderIdx}].coverage`
                        ],
                    ]};
                }

// convert numeric rider monthly premium amount to a string formatted as currency
                const riderPremiumstr =
riderPremium?.toLocaleString('en-Us', { style: 'currency', currency: 'usD' ) ??'?.??';

                // add rider data to the application data fields map
                this.setMapValue(dataFieldsMap, dfi.RiderName(riderIdx), riderName);
this.setMapValue(dataFieldsMap, dfi.RiderProductCode(riderIdx), riderProductCode);
this.setMapValue(dataFieldsMap, dfi.RiderCoverage(riderIdx), `${riderCoverage}`); // convert int to string
                this.setMapValue(dataFieldsMap, dfi.RiderPremium(riderIdx), riderPremiumStr);
                this.setMapValue(dataFieldsMap, dfi.RiderSelected(riderIdx), 'true');
            }
        }
        return undefined;
    }

    public verifyRequiredAppFields(
        opName: string.
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        res: MicroserviceResponse
    ): MicroserviceResponse | undefined {
        const productCode =
requestBody?.productCode l requestBody?.insuranceProductCode || requestBody?.chosenQuote?.productCode;
const cuContractNumber = requestBody?.creditUnion?.contractNumber || requestBody?.contractNumber;
        const stateAbbr =
requestBody?.applicant?.state || requestBody?.stateAbbr || requestBody?.quoteRequest?.stateAbbr;
        const zipCode = requestBody?.applicant?.postalCode || requestBody?.zipCode;
let sex = requestBody?.applicant?.gender || requestBody?.sexAtBirth || requestBody?.quoteRequest?.sexAtBirth;
        let dob =
requestBody?.applicant?.dateofBirth || requestBody?.dateofBirth || requestBody?.quoteRequest?.dateofBirth;
const coverage = requestBody?.coverageAmount || requestBody?.coverage || requestBody?.chosenQuote?.coverage;
        const appExperience = requestBody?.appExperience;

        // check product code is provided
        if (undefined === productCode) {
            logger.warn(`${opName} - missing or invalid productCode`, {
                correlationId: corrId,
                cuContractNumber,
                productCode,
            });
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_PRODUCT_CODE', 'Missing or Invalid productCode.', 'productCode'),
            ]];
        }

        // check that contract number is 8 char, if provided
if (undefined !== cuContractNumber && cuContractNumber.length !== 0 && cuContractNumber.length !== 8) {
            logger.warn(`${opName} - invalid contract number (must be 8 digits)`, {
                correlationId: corrId,
                cuContractNumber,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_INVALID_CONTRACT_NUMBER',
                     'Invalid Contract Number. Must be 8 characters.',
                     'contractNumber'
                },
            ]];
        }

        // check stateAbbr or zipCode is provided
        if (!stateAbbr && !zipCode){
            logger.warn(`${opName} - missing state abbreviation or zip code`, {
                correlationId: corrId,
                cuContractNumber,
                stateAbbr,
                zipCode,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_MISSING_STATE_ABBR_OR_ZIP',
                     'Missing State Abbreviation or Postal Code.',
                     'applicant.postalCode'
                },
            ]];
        }

        // check stateAbbr is valid, if provided
        if (stateAbbr && stateAbbr.length !== 2) {
            logger.warn(`${opName} - invalid state abbreviation`, {
                correlationId: corrId,
                cuContractNumber,
                stateAbbr,
            });
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_STATE_ABBR', 'Invalid State Abbreviation.', 'applicant.state'),
            ]];
        }

        // check zipCode is valid, if provided
        if(
            undefined !== zipCode &&
            zipCode.length !== 0 &&
            (zipCode.length !== 5  !Number.isInteger(Number(zipCode)) || Number(zipCode) < 0)
        } {
            logger.warn(`${opName} - invalid postal code`, {
                correlationId: corrId,
                cuContractNumber,
                stateAbbr,
            });
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_INVALID_ZIP_CODE', 'Invalid Postal Code. Must be 5 digits.', 'applicant.postalCode'),
            ]];
        }

        // check valid sexAtBirth provided
        if (undefined === sex || sex.length === 0) {
            logger.warn(`${opName} - missing sex at birth`, {
                correlationId: corrId,
                cuContractNumber,
                sexAtBirth: sex,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_MISSING_SEX_AT_BIRTH',
                     'The sex at birth of the insured must be specified.',
                     'applicant.gender'
                },
            ]];
        }
        if (sex[o].toLocaleUpperCase() !== 'M' && sex[o].toLocaleUpperCase() !== 'F') {
            logger.warn(`${opName} - unsupported sex at birth specified`, {
                correlationId: corrId,
                cuContractNumber,
                sexAtBirth: sex,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'UNSUPPORTED_SEX_AT_BIRTH',
                     `An unsupported value for Sex at Birth (${sex}) was specified.`,
                     'applicant.gender'
                },
            ]];
        }
         // check valid dateofBirth provided
        if (undefined === dob || dob.length === 0) {
            logger.warn(`${opName} - missing date of birth`,
                correlationId: corrId,
                cuContractNumber,
                dateofBirth: dob,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_MISSING_DATE_OF_BIRTH',
                     'The date of birth of the applicant is required for the insured.',
                     'applicant.dateofBirth'
                },
            ]];
        }
        // reformat mm/dd/yyyy to yyyy-mm-dd, if needed
        const regExChkMDY = /(0[1-9]|1[012])[- /.](0[1-9][12]\d|3[01])[- /.](19|20)\d\d/;
        if ((regExChkMDY.exec(dob)) {
            const reformat = dob.replace(/(\did)\/(\did)\/(\d{4})/, '$3-$1-$2');
            logger.warn(`${opName} - reformat DoB`, {
                correlationId: corrId,
                cuContractNumber,
                reqDOB: dob,
                newDOB: reformat,
            });
            dob = reformat;
        }
        const dateTest = moment(dob, 'YYYY-MM-DD').endof('day');
        if (!dateTest.isValid() || dateTest.isSameOrAfter()) {
            logger.warn(`${opName} - invalid date of birth`, {
                correlationId: corrId,
                cuContractNumber,
                dateofBirth: dob,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_INVALID_DATE_OF_BIRTH',
                     'A valid date of birth in the past is required for the insured.',
                     'applicant.dateofBirth'
                },
            ]];
        }
        // check coverage is provided and valid
        if (undefined === coverage || !Number.isInteger(coverage)) {
            logger.warn(`${opName} - missing or invalid coverage amount`,
                correlationId: corrId,
                cuContractNumber,
                coverage,
            });
            return responseBuilder.BadRequest(res, [
                new ApiError(
                     'ERR_INVALID_COVERAGE',
                     'Missing or Invalid coverage amount. Must be an integer value.',
                     'coverageAmount'
                },
            ]];
        }

sex = sex[o].toLocaleUpperCase() === 'M' ? 'Male' : 'Female'; // normalize to spelled out gender so we match options for gender field in application flow

        insuranceApp.productCode = productCode;
        this.setMapValue(dataFieldsMap, dfi.LifeInsuranceProductCode, productCode);

this.setMapValue(dataFieldsMap, dfi.CollectCitizenship, productCode === '2017 SITERM80B2' ? 'true' : 'false');

        insuranceApp.creditUnionContractNumber = cuContractNumber;
        this.setMapValue(dataFieldsMap, dfi.RefererContractNumber, cuContractNumber);

        this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressState, stateAbbr);
        this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressState, stateAbbr);
        this.setMapValue(dataFieldsMap, dfi.DateOfBirth, dob);
this.setMapValue(dataFieldsMap, dfi.DateOfBirthFormatted, moment(dob, 'YYYY-MM-DD').format('MM/DD/YYYY')):

        this.setMapValue(dataFieldsMap, dfi.QuoteDoB, dob);
        this.setMapValue(dataFieldsMap, dfi.Gender, sex);

        dataFieldsMap.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, coverage)
        };
        dataFieldsMap.set(
            dfi.showStoliQuestions,
            new InsuranceAppDataValue(
                dfi.showStoliQuestions,
                 ' ${parseDollarString(coverage) > 5ooo0 && appExperience !== 'AA'}'
            }
        };

        try {
            if (undefined !== dob){
                const [year, month, day] = dob.split('-');
                const birthDate = new Date(year, month - 1, day);
                const today = new Date();
                let age = today.getFullYear() - birthDate.getFullYear();
                const monthDiff = today.getMonth() - birthDate.getMonth();

                I/ Adjust age if the birthday hasn't happened yet this year
if (monthDiff < 0 ll(monthDiff === 0 && today.getDate() < birthDate.getDate())){
                    age--;
                }
                this.setMapValue(dataFieldsMap, dfi.ApplicantAge,`${age}`);
                this.setMapValue(dataFieldsMap, dfi.Age0ver65, `${age > 65}`);

                // Buyers Guide logic: CA requires age > 65, GA/IL/WA/WI any age
                const isCAState = stateAbbr === 'CA';
                const otherBuyersGuideStates = ['GA', 'IL', 'WA', 'WI'];
const requiresBuyersGuide = (isCAState && age > 65) || otherBuyersGuideStates.includes(stateAbbr);
                this.setMapValue(dataFieldsMap, dfi.BuyersGuideState, `${requiresBuyersGuide}');

                this.setMapValue(dataFieldsMap, dfi.IsGAState, '${stateAbbr === 'GA'}');
                this.setMapValue(dataFieldsMap, dfi.IsCAState,'${stateAbbr === 'CA'}');
this.setMapValue(dataFieldsMap, dfi.IsILWAWIState, '${['IL', 'WA', 'WI'].includes(stateAbbr)}');
                this.setMapValue(dataFieldsMap, dfi.IsMEState, '${stateAbbr === 'ME'}');
                this.setMapValue(dataFieldsMap, dfi.IsPAState,'${stateAbbr === 'PA'}');
            }
        catch(err){
logger.warn(`${opName} - ERRoR calculating age`, { correlationId: corrId, dob, error: err.message );
        }

        return undefined;
    }

    public mapCommonRequestFieldsToApp(
        requestBody: any,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        coreProduct: any
    ): undefined {
        const tUse = requestBody?.tobaccoUse;
        let tUsestr = -'
        if (typeof tUse === 'boolean') {
            tUsestr = tuse ? 'true' : 'false';
        }
        if (typeof tuse === 'string') {
            tUsestr = tUse;
        }
        logger.info('Tobacco Use', { specifiedAs: tUse, stringValue: tUsestr });
        this.setMapValue(dataFieldsMap, dfi.TobaccoUse, tUsestr);
        this.setMapValue(dataFieldsMap, dfi.BillingMethod, requestBody?.billingMethod || 'ACH');
        this.setMapValue(
            dataFieldsMap,
            dfi.BillingFrequency.
            requestBody?.billingFrequency || requestBody?.chosenPremium?.frequency || 'Monthly'
        };
this.setMapValue(dataFieldsMap, dfi.LifeInsuranceProductType, `${coreProduct?.subtype}${coreProduct?.type}`);
        const genDocs = requestBody?.createDocuments ?? true;
        this.setMapValue(dataFieldsMap, dfi.CreateDocuments, genDocs ? 'true' : 'false');

        let underwritingClass = requestBody?.underwritingClass;
        // Apply default logic if underwritingClass is not provided
        if(!underwritingClass){
            underwritingClass = insuranceApputils.determineDefaultUnderwritingClass(
                requestBody.productCode?.toString(),
                tUse?.toString()
            };
        }
        this.setMapValue(dataFieldsMap, dfi.startAppUnderwritingClass, underwritingClass);

        return undefined;
    }

    public async mapCASV1RequestFieldsToApp(
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        otherValues: Record<string, string>
    ): Promise<undefined> {
        I/ Set startup data fields.
        this.setInitialstartupData(requestBody, insuranceApp, dataFieldsMap, otherValues);

        I/ Set the ssN and organization data fields.
        await this.setSSNAndOrgData(corrId, requestBody, dataFieldsMap);

        // Set beneficiary Data
        this.setBeneficiaryData(corrId, requestBody, dataFieldsMap);

        // Set the branding fields
        await this.setCoBrandingData(corrId, requestBody, insuranceApp, dataFieldsMap);

        return undefined;
    }

    public fetchLocationFromzip = async (
        corrId: string,
        tenantId: string,
        zipCode: string.
        logData: LogData = {}
    ): Promise<any> => {
        try {
const cityStates = await dlxusPSApiclient.getCityStates(corrId, zipCode, tenantId, null, logData);

logger.debug('Successfully retrieved city states from zip', { citystates, ...logData });
            return cityStates;
        } catch {
            logger.error('ERRoR - Cannot read city states from zip', { zipCode, ...logData ):
        }
        return undefined;
    };

    public async getQuoteForApp(
        corrId: string,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        insuranceApp: InsuranceApplication,
        logData: LogData = {}
    ): Promise<any> {
        let foundQuote: any;
        const tobaccoUse = dataFieldsMap.get(dfi.TobaccoUse)?.value?.toLocaleLowerCase();
        let tUseBool = false;
        if (tobaccoUse === '1' | tobaccoUse === 'true' || tobaccoUse === 'yes') {
            tUseBool = true;
        }
        const quoteParams = {
channel: dataFieldsMap.get(dfi.ApplicationExperience)?.value === 'AA' ? 'Telephone' : 'online',
            serviceProvider: dataFieldsMap.get(dfi.LifeInsuranceServiceProvider)?.value,
            primaryContractNumber: dataFieldsMap.get(dfi.StartAppPartnerContractNumber)?.value,
            secondaryContractNumber: dataFieldsMap.get(dfi.StartAppCuContractNumber)?.value,
            residencestateAbbr: dataFieldsMap.get(dfi.ApplicantCurrentAddressState)?.value,
            residenceZipCode: dataFieldsMap.get(dfi.ApplicantCurrentAddressZipCode)?.value,
            sexAssignedAtBirth: dataFieldsMap.get(dfi.Gender)?.value,
            dateOfBirth: dataFieldsMap.get(dfi.QuoteDOB)?.value,
            tobaccoUse: tUseBool,
// INFo NoTE - do not send this field so we get all options back. billingFrequency: dataFieldsMap.get(dfi.BillingFrequency)?.value,
            billingMethod: dataFieldsMap.get(dfi.BillingMethod)?.value,
            requestingSystemName: 'FICus',
            productCode: insuranceApp?.productCode, // dfi.LifeInsuranceProductCode
        } as any;

        try {
            const payload = await ipaApiclient.generateQuote(corrId, quoteParams);

            if(payload){
                // eslint-disable-next-line no-restricted-syntax
                for (const quote of payload.quotes)
if (quote.productCode?.toLocaleLowerCase() === insuranceApp.productCode?.toLocaleLowerCase()) {
                        if (quote.isEligible && quote.coverageoptions?.length > 0) {
                            foundQuote = quote;
                            insuranceApp.quoteJsoN = JSON.stringify(quote);
// add this back in if you need to see the quote object for local debugging: quote: insuranceApp.quoteJsoN,
                            logger.debug('Received Quote', {
                                correlationId: corrId,
                                quoteParams,
                                   .logData,
                            });

this.setPrimaryPremiumFromQuote(dataFieldsMap, insuranceApp, quote, corrId, logData);
this.setRiderPremiumsFromQuote(dataFieldsMap, insuranceApp, quote, corrId, logData);
                        else{
// add this back in if you need to see the quote object for local debugging: quote: insuranceApp.quoteJsoN,
                            logger.info('Received Quote with Errors', {
                                correlationId: corrId,
                                quoteParams,
                                   .logData,
                            });
                        }
                        break; // break from looking at remaining quotes
                    }
                }
            }
        catch(err)
            logger.warn('WARN - failed to get quote', {
                correlationId: corrId,
                quoteParams,
                msg: err.message,
                error: err,
                   logData,
            });
            return undefined;
        }
        return foundQuote;
    }

    public getPrimaryCoverageoptions(
        quote: any.
        underwritingClass: string,
        corrId: string,
        logData: LogData = {}
    ): any {
        let coverageoptions = quote?.coverageoptions; // default to standard coverage options
        I/ add this back in if you need to see the quote object for local debugging: quote,
        logger.info('INFo - Coverage Options at start', {
            correlationId: corrId,
            coverageoptions,
              ..logData,
        });

        // find matching underwriting coverage options
        const coverageoptionsNew = [];
        for (let tierIdx = 0; tierIdx < quote?.coverageoptions?.length; tierIdx++) {
            if(
                quote?.coverageoptions[tierIdx]?.underwritingDescription
                    ?.toString()
                     .toLocaleLowerCase()
                     .includes(underwritingClass.toString().toLocaleLowerCase())
            } {
                logger.info('Use Matched Underwriting Coverage Options', {
                    correlationId: corrId,
                    underwritingClass,
                      ..logData,
                });
                coverageoptionsNew.push(quote?.coverageOptions[tierIdx]);
            }
        }
        if ((coverageoptionsNew.length > 0) {
            coverageoptions = coverageoptionsNew;
        }
        return coverageoptions;
    }

    public setPrimaryPremiumFromQuote(
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        insuranceApp: InsuranceApplication,
        quote: any.
        corrId: string,
        logData: LogData = {}
    ): void {
        const coverage = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
        const frequency = dataFieldsMap.get(dfi.BillingFrequency)?.value ?? 'Monthly';
        const underwritingClass = insuranceApputils.getUnderwritingClass(dataFieldsMap);
const coverageoptions = this.getPrimaryCoverageoptions(quote, underwritingClass, corrId, logData);

        logger.info('Look for Premium from Quote', {
            correlationId: corrId,
            frequency,
            coverage,
            underwritingClass,
            coverageoptions,
               .logData,
        });
        if (undefined !== coverage && undefined !== coverageoptions) {
logger.debug('INFo - starting to loop through coverageoptions', { correlationId: corrId });
            /* eslint-disable-next-line no-restricted-syntax */
            for (const option of coverageoptions) {
                // use "for of" loop so we can break once we find matching coverage level
logger.debug('INFo - looping through coverageOptions', { correlationId: corrId
if (frequency?.toLocaleLowerCase() === option.billingFrequency?.toLocaleLowerCase()) {
                    logger.debug('INFo - Found Frequency Coverage in Quote', {
                        correlationId: corrId,
                        frequency.
                        coverage,
                          .logData,
                    });
                    option.coveragePremiums?.forEach((coveragePremium: any) => {
                        if (coveragePremium.coverage.toString() === coverage.toString()) {
logger.debug('INFo - found coverage amount in coveragePremium', { correlationId: corrId });
                            const premiumVal = coveragePremium.premium;
                            const amountstr = premiumVal.toLocaleString('en-us', {
                                style: 'currency',
                                currency: 'USD',
                            });
                            dataFieldsMap.set(
                                dfi.BillingAmount,
                                new InsuranceAppDataValue(dfi.BillingAmount, amountStr)
                             };
                            dataFieldsMap.set(
                                dfi.paymentAmountFreq,
new InsuranceAppDataValue(dfi.PaymentAmountFreg, '${amountStr) ${frequency})
                             };
                            logger.info('BILLING: Set Premium from Quote', {
                                correlationId: corrId,
                                premium: amountstr,
                                frequency,
                                coverage,
                                   logData,
                            });
                        }
                    });
                    break; // break from looking at remaining coverages
                }
            }
        }
    }

    public setRiderPremiumsFromQuote(
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        insuranceApp: InsuranceApplication,
        quote: any.
        corrId: string,
        logData: LogData = {}
    ): void {
        const frequency = dataFieldsMap.get(dfi.BillingFrequency)?.value ?? 'Monthly';
        const underwritingClass = insuranceApputils.getUnderwritingClass(dataFieldsMap);

        for (let riderIdx = ; riderIdx < riderUtils.MAX_RIDERS; riderIdx++) {
            const riderProductCode = dataFieldsMap.get(dfi.RiderProductCode(riderIdx))?.value;
            if (undefined !== riderProductCode) {
const riderCoverage =`${dataFieldsMap.get(dfi.RiderCoverage(riderIdx))?.value}`;
                const currentPremium = dataFieldsMap.get(dfi.RiderPremium(riderIdx))?.value;
                logger.info('Update Rider Premium',
                    correlationId: corrId,
                    frequency.
                    riderProductCode,
                    riderCoverage,
                    underwritingClass,
                    currentPremium,
                      ..logData,
                });

                const riderQuote = riderUtils.findRiderQuote(quote, riderProductCode);
                if (undefined !== riderQuote) {
                    const riderCoverageOptions = riderUtils.getRiderCoverageoptionsForClass(
                        riderQuote,
                        underwritingClass
                    ];
                    const riderPremium = riderUtils.findRiderPremium(riderCoverageoptions,
                    if (undefined !== riderPremium) {
                        const riderPremiumStr = riderPremium.toLocaleString('en-Us', {
                            style: 'currency',
                            currency: 'USD',
                        });
this.setMapValue(dataFieldsMap, dfi.RiderPremium(riderIdx), riderPremiumStr);
                        logger.info('Rider Premium Set', {
                            correlationId: corrId,
                            frequency,
                             riderProductCode,
                            underwritingClass,
                            premium: riderPremiumstr,
                            prevPremium: currentPremium,
                               logData,
                        });
                    }
                }
            }
        }

        const coverage = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
const coverageoptions = this.getPrimaryCoverageoptions(quote, underwritingClass, corrId, logData);
        // find the base premium from the quote for the selected coverage and frequency
        const matchingoption = (coverageoptions ?? []).find((option: any) =>
isFrequencyEqual(frequency?.toLocaleLowerCase() ?? '', option.billingFrequency?.toLocaleLowerCase() ?? '')
        };
        const matchingCoverage = matchingoption?.coveragePremiums?.find(
            (cp: any) => cp.coverage.toString() === coverage?.toString()
        };
        const basePremium = matchingCoverage?.premium ?? O;

        // sum premiums only for selected riders
        const riderTotal = Array.from({ length: riderUtils.MAX_RIDERS }, (_, i) => ({
            selected: dataFieldsMap.get(dfi.RiderSelected(i))?.value,
            premium: dataFieldsMap.get(dfi.RiderPremium(i))?.value,
        ↑)).reduce(
(sum: number, rider:  selected: string | undefined; premium: string | undefined }) "v
sum + (rider.selected === 'true' && rider.premium ? parseDollarstring(rider.premium) : 0),

        };
const premiumFreg = basePremium.toLocaleString('en-us', { style: 'currency', currency:'USD' );
        if (undefined !== matchingCoverage) {
// FIELD-BILLING-AMOUNT is the primary product premium only; riders are tracked separately
dataFieldsMap.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, premiumFreq));
        }
        dataFieldsMap.set(
            dfi.BasePremiumAmountFreg,
            new InsuranceAppDataValue(dfi.BasePremiumAmountFreq, `${premiumFreq} ${frequency}`)
        };

const totalstr = (basePremium + riderTotal).toLocaleString('en-Us', { style: 'currency', currency: 'usD' });
        dataFieldsMap.set(
            dfi.paymentAmountFreq,
            new InsuranceAppDataValue(dfi.PaymentAmountFreg, `${totalstr} ${frequency}`)
        };
    }

    public isValidEmail(emailAddr?: string | null, corrId?: string): boolean {
        if ((undefined === emailAddr || emailAddr === null || emailAddr.length < 1) {
logger.warn('wARN - email address undefined or empty', { correlationId: corrId, emailAddr );
            return false;
        }

        // If the email contains "(" and ")", automatically consider it valid
// (Emails can have comments. However, validating syntax and correct usage is difficult.)
        // Example: john(comment)doe@gmail.com
        if (emailAddr.includes('(')&& emailAddr.includes(')')){
logger.debug('email considered valid, contains a comment in ()', { correlationId: corrId, emailAddr });
            return true;
        }

// If the email contains at least two instances of the quotes symbol ("), automaticallyconsider it valid
// (Emails can have quoted strings. However, validating syntax and correct usage is difficult.)
        // Example: "john-doe"@gmail.com
        const quoteCount = emailAddr.split(*"')?.length;
        if (quoteCount >= 3){
logger.debug('email considered valid, contains a quoted string', { correlationId: corrId, emailAddr });
            return true;
        }

// This is the criteria for a bad email based on the wiki page for Email Address(https://en.wikipedia.org/wiki/Email_address), which talks a lot about validation.
        I/ 1. The email does not have an @ and a period
          2. The email contains consecutive periods
           3. The email contains multiple @'s
         // 4. The email has empty parts (such as test@.com or "@gmail.com" or "test@gmail")
        // 5. Local part starts with a period (such as .test@gmail.com)
         / 6. Local part ends with period (such as test.@gmail.com)
         // 7. Domain part starts with period or hyphen (such as test@.gmail.com)
        // 8. Domain part ends with period or hyphen (such as "test@gmail.com-)
         // 9. There are invalid characters in local part (such as "te[st@gmail.com")
// 10. Valid characters in local part: Letters, Numbers, and these characters!#$%&'*+-/=?^_^{|}～。
        // 11. There are invalid characters in domain part (such as test@gmaail.com)
        // 12. Valid characters in domain part: Letters, Numbers, hyphens, and periods

// This RegEx is based on Feature #2726177 description in Azure (PBI 2962628 for FICuSeApp)
const pattern = String.raw'^((?:[a-z\d!#$%&'*+/=?^_\'{|}~-]+(?:\.[a-z\d!#$%&'*+/=?^_1'{I}~-J+)*/1"(?: [ix01-Ix08ix0b\x0c\x0e-\x1f\x21\x23-\x5b\x5d-\x7f]I11[\x01-\x09\x0bix0cix0e-Ix7f])*")@(?:(?:[a-z\d](?:[a-zid-]*[a-zid])?\.)+[a-z\d](?:[a-z\d-]*[a-z\d])?|\[(?:(?:25[0-5]2[0-4]id|[01]?\did?)\.){3}(?:25[0-5]|2[0-4]\d][01]?\d\d?|[a-z\d-]*[a-z\d]:(?: [x01-(x08\x0b\x0c\x0e-(x1f\x21-\x5a(x53-(x7f1/1l[(x01-(x09\x0b\x0cix0e-(x7fj)+)\j))$';

        // If the email matches the regular expression, it is valid
        const regex = new RegExp(pattern, 'ig');

        const matches = emailAddr.match(regex);
        if (matches === null){
logger.warn('wARN - email address invalid based on regex', { correlationId: corrId, emailAddr );
            return false;
        }

        logger.debug('email valid', { correlationId: corrId, emailAddr });
        return true;
    }

    public setMapValue(
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        field: string,
        value: string | boolean | number | null | undefined
    ) {
        if(
            undefined !== value &&
            value !== null &&
            value !== ＇ &&
            ['string','boolean','number'].includes(typeof value)
        } {
            dataFieldsMap.set(field, new InsuranceAppDataValue(field, value.toString()));
        }
    }

    /**
     * Sets a smorgasbord of data at the start up section within the data field
     * map provided. Some of this data that is assigned includes but is not
     * limited to the following:
     * - Billing Frequency
     * - Start App Ancillary data
     * - Applicant personal information
     >
     * Please see the code for the full list.
     * @param requestBody The request body received from our frontend
       @param insuranceApp The insurance app UI data
* @param dataFieldsMap The current data fields mapping to be saved to the database. Thisis modified within this method.
      @param otherValues Additional data. Should contain the city and state data
     */
    private setInitialstartupData(
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        otherValues: Record<string, string>
    ): void {
        // if billingFrequency was specified as a number, convert to strings used by CASv2
        if (undefined === requestBody?.billingFrequency) {
            this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Monthly');
        else{
            switch (requestBody?.billingFrequency){
                case 'o':
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'None');
                    break;
                case '1':
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Monthly');
                    break;
                case '3':
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Quarterly');
                    break;
                case '6':
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Semiannual');
                    break;
                case '12':
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Annual');
                    break;
                default:
                    this.setMapValue(dataFieldsMap, dfi.BillingFrequency, 'Monthly');
                    break;
            }
        }

        this.setMapValue(dataFieldsMap, dfi.StartAppChannel, requestBody?.channel);
this.setMapValue(dataFieldsMap, dfi.StartAppBestTimeToCall, requestBody?.bestTimeToCall);
        this.setMapValue(dataFieldsMap, dfi.StartAppAgentId, requestBody?.agentId);
        this.setMapValue(dataFieldsMap, dfi.StartAppofferAgentId, requestBody?.offerAgentId);
this.setMapValue(dataFieldsMap, dfi.StartAppExternalTrackingId, requestBody?.externalTrackingId);
        insuranceApp.coBrandingTrackingId = requestBody?.externalTrackingId;
        this.setMapValue(dataFieldsMap, dfi.StartAppApplicationSource, requestBody?.appSource);
        insuranceApp.source = requestBody?.appSource;
        this.setMapValue(dataFieldsMap, dfi.StartAppAgentSite, requestBody?.agentSite);
this.setMapValue(dataFieldsMap, dfi.StartAppMarketingSequenceNumber, requestBody?.marketingSequenceNumber);
        if (undefined !== requestBody?.replacementIndicator) {
            this.setMapValue(
                dataFieldsMap,
                dfi.StartAppReplacementIndicator,
requestBody.replacementIndicator === 1 || requestBody.replacementIndicator === true ? 'true' : 'false'
            };
        }

this.setMapValue(dataFieldsMap, dfi.StartAppUrlSuccessRedirect, requestBody?.urls?.successRedirectUrl);
        this.setMapValue(dataFieldsMap, dfi.StartAppUrlDeclineRedirect,
this.setMapValue(dataFieldsMap, dfi.StartAppUrlstartOver, requestBody?.urls?.startoverUrl);
        this.setMapValue(dataFieldsMap, dfi.StartAppUrlSource, requestBody?.urls?.sourceUrl);
this.setMapValue(dataFieldsMap, dfi.StartAppUrlCancel, requestBody?.urls?.sourceUrl); // override default "Cancel" redirect from product, with the "Source" redirect provided bypartner
        this.setMapValue(
            dataFieldsMap,
            dfi.StartAppUrlPrescriptionDecline,
            requestBody?.urls?.prescriptionDeclineRedirectUrl
        };

this.setMapValue(dataFieldsMap, dfi.StartAppPhoneHeader, requestBody?.phoneNumbers?.headerPhoneNumber);
this.setMapValue(dataFieldsMap, dfi.StartAppPhoneContact, requestBody?.phoneNumbers?.contactPhoneNumber);
this.setMapValue(dataFieldsMap, dfi.StartAppPhoneConfirm, requestBody?.phoneNumbers?.confirmationPhoneNumber):
this.setMapValue(dataFieldsMap, dfi.StartAppPhoneDecline, requestBody?.phoneNumbers?.declinePhoneNumber);

        this.setMapValue(dataFieldsMap, dfi.StartAppWebUserId, requestBody?.web?.userId);
        this.setMapValue(dataFieldsMap, dfi.StartAppWebSessionId, requestBody?.web?.sessionId);
this.setMapValue(dataFieldsMap, dfi.StartAppWebABTesting, requestBody?.web?.abTestingParameter);
        this.setMapValue(dataFieldsMap, dfi.StartAppWebDeviceId, requestBody?.web?.deviceId);

        this.setMapValue(dataFieldsMap, dfi.StartAppCrmQuoteId, requestBody?.crm?.quoteId);

this.setMapValue(dataFieldsMap, dfi.StartAppPartnerCode, requestBody?.partner?.partnerCode);
this.setMapValue(dataFieldsMap, dfi.StartAppPartnerContractNumber, requestBody?.partner?.contractNumber);
this.setMapValue(dataFieldsMap, dfi.StartAppPartnerOrgNumber, requestBody?.partner?.organizationNumber);

this.setMapValue(dataFieldsMap, dfi.StartAppCUCode, requestBody?.creditUnion?.partnerCode);
this.setMapValue(dataFieldsMap, dfi.StartAppcUContractNumber, requestBody?.creditUnion?.contractNumber);
this.setMapValue(dataFieldsMap, dfi.StartAppCUOrgNumber, requestBody?.creditUnion?.organizationNumber);
        insuranceApp.creditUnionContractNumber = requestBody?.creditUnion?.contractNumber;

this.setMapValue(dataFieldsMap, dfi.StartAppAnalyticsSource, requestBody?.analytics?.source);
this.setMapValue(dataFieldsMap, dfi.StartAppAnalyticsMedia, requestBody?.analytics?.media);
this.setMapValue(dataFieldsMap, dfi.StartAppAnalyticsCampaign, requestBody?.analytics?.campaign):
this.setMapValue(dataFieldsMap, dfi.StartAppAnalyticsContent, requestBody?.analytics?.content);
this.setMapValue(dataFieldsMap, dfi.StartAppAnalyticsKeyword, requestBody?.analytics?.keyword);

this.setMapValue(dataFieldsMap, dfi.ApplicantFirstName, requestBody?.applicant?.firstName);
this.setMapValue(dataFieldsMap, dfi.ApplicantMiddleName, requestBody?.applicant?.middleName);
this.setMapValue(dataFieldsMap, dfi.ApplicantLastName, requestBody?.applicant?.lastName);
        this.setMapValue(dataFieldsMap, dfi.ApplicantSuffix, requestBody?.applicant?.suffix);
        insuranceApp.insuranceAppFirstName = requestBody?.applicant?.firstName;
        insuranceApp.insuranceAppLastName = requestBody?.applicant?.lastName;

        this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressLine1,
this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressLine2, requestBody?.applicant?.address2);
this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressLine3, requestBody?.applicant?.address3);
        this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressCity, otherValues?.city);
        this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressState, otherValues?.state);
this.setMapValue(dataFieldsMap, dfi.ApplicantCurrentAddressZipCode, requestBody?.applicant?.postalCode);

this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressLine1, requestBody?.applicant?.address1):
this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressLine2, requestBody?.applicant?.address2):
this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressLine3, requestBody?.applicant?.address3):
        this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressCity, otherValues?.city):
        this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressState, otherValues?.state);
this.setMapValue(dataFieldsMap, dfi.ApplicantMailingAddressZipCode, requestBody?.applicant?.postalCode);

this.setMapValue(dataFieldsMap, dfi.ApplicantPhoneHome, requestBody?.applicant?.phoneNumber);
this.setMapValue(dataFieldsMap, dfi.ApplicantEmail, requestBody?.applicant?.emailAddress);
    }

    /**
     * Sets the SsN and Organization data within the 'dataFieldsMap' provided.
     * This method is 'async', as we actually call out to the DLX Encryption API
     * and Insurance Provider API for the SsN and Organization data
      *(respectively).
     * @param corrId The GuID utilized for logging purposes.
      @param requestBody The request body received from our frontend
* @param dataFieldsMap The current data fields mapping to be saved to the database. Thisis modified within this method.
     */
    private async setssNAndorgData(
        corrId: string,
        requestBody: any,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void> {
        const ssn = requestBody?.applicant?.socialSecurityNumber;
        if (undefined !== ssn && ssn.length >= 9) {
            const ssnEncrypted = await dlxEncryptionApiclient.encryptssN(corrId, ssn,
            // verify encryption service was successful
            if (ssnEncrypted !== null && ssnEncrypted?.length > 0) {
                this.setMapValue(dataFieldsMap, dfi.ApplicantssN, ssnEncrypted);
            }
        }

// Map additional fields not provided in the CAs request but needed for Google Analytics later.
        if (undefined !== requestBody?.partner?.contractNumber) {
const partnerorg = await ipaApiclient.getorgInfo(corrId, requestBody.partner.contractNumber);
            this.setMapValue(
                dataFieldsMap,
                dfi.StartAppPartnerOrgName,
                partnerOrg.legalName ?? partnerOrg.operationalName ?? partnerOrg.marketingName
            };
this.setMapValue(dataFieldsMap, dfi.StartAppPartnerOrgType, partnerOrg?.organizationType ?? 'UNKNOwN');
        }
    }

    /**
     * Sets the beneficiary data within the 'dataFieldsMap' provided.
      @param corrId The GuID utilized for logging purposes.
      @param requestBody The request body received from our frontend
* @param dataFieldsMap The current data fields mapping to be saved to the database. Thisis modified within this method.
     */
    private setBeneficiaryData(
        corrId: string,
        requestBody: any,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): void {
        const internal = [];
        if (undefined !== requestBody?.beneficiaries) {
            for (let i = 0; i < requestBody.beneficiaries.length; i++) {
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-RELATIONSHIP-${i}`,
                    requestBody.beneficiaries[i].relationship?.toLocaleUpperCase()
                };

                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-FIRST-NAME-${i}`,
                    requestBody.beneficiaries[i].firstName
                };
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-MIDDLE-NAME-${i}`,
                    requestBody.beneficiaries[i].middleName
                };
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-LAST-NAME-${i}`,
                    requestBody.beneficiaries[i].lastName
                };
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-SUFFIX-${i}`,
                    requestBody.beneficiaries[i].suffix?.toLocaleUpperCase()
                };

                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-TYPE-${i}`,
                    requestBody.beneficiaries[i].type || 'Person'
                };
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-DESIGNATION-${i}`,
                    requestBody.beneficiaries[i].designation || 'Primary'
                };
                this.setMapValue(
                    dataFieldsMap,
                     `FIELD-BENEFICIARY-ALLOCATION-PERCENTAGE-${i}`,
                    requestBody.beneficiaries[i].allocationPercentage
                };

                const internalRec: any = {
relationship:this.getBeneField(requestBody.beneficiaries[i].relationship).toLocaleUpperCase(),
                    firstName: this.getBeneField(requestBody.beneficiaries[i].firstName),
                    middleName: this.getBeneField(requestBody.beneficiaries[i].middleName),
                    lastName: this.getBeneField(requestBody.beneficiaries[i].lastName),
                    suffix: this.getBeneField(requestBody.beneficiaries[i].suffix),
                    orgName: this.getBeneField(requestBody.beneficiaries[i].orgName),
                    address1: this.getBeneField(requestBody.beneficiaries[i].address1),
                    address2: this.getBeneField(requestBody.beneficiaries[i].address2),
                    city: this.getBeneField(requestBody.beneficiaries[i].city),
                    stateAbbr: this.getBeneField(requestBody.beneficiaries[i].stateAbbr),
                    zipCode: this.getBeneField(requestBody.beneficiaries[i].zipCode),
                };
                // Clear unused keys
                Object.keys(internalRec).forEach((key) =>
                    internalRec[key] === undefined ? delete internalRec[key] : {}
                };

                internal.push(internalRec);

// if more than one, set FIELD-ADD-OTHER-BENEFICIARY of previous to "true" so subsequent entry displays in segment
                if(i>o){
this.SetMapValue(dataFieldsMap, `FIELD-ADD-OTHER-BENEFICIARY-${i - 1}`, 'true');
                }
            }
            logger.info('Internal Beneficiaries', { correlationId: corrId, internal });
            dataFieldsMap.set(
                 'GROUP-ADD-BENEFICIARIES-HIDDEN-FIELD',
new InsuranceAppDataValue('GROUP-ADD-BENEFICIARIES-HIDDEN-FIELD', JSON.stringify(internal))
            };
        }
    }

    /**
     * This sets the co-branding information, specifically which contract number
     * we want to use for branding as well as the image data and display name.
     >
     * The following logic drives the co-branding information
       - For co-branding, here is the logic in English:
         - If the partner"s contract number exists, use the partner for co-branding.
         - otherwise, use the credit union for co-branding.
         UNLEss the partner contract number exists in the configured list. Then we do this:
          - If the credit union"s contract number exists, use the credit union for co-branding.
         - Otherwise, use the partner for co-branding.
       @param corrId The GuID utilized for logging purposes.
       @param requestBody The request body received from our frontend
      @param insuranceApp The insurance app UI data. This is modified as part of this method.
* @param dataFieldsMap The current data fields mapping to be saved to the database. Thisis modified within this method.
     */
    private async setCoBrandingData(
        corrId: string,
        requestBody: any,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void> {
        const partnerContract = requestBody?.partner?.contractNumber;
        const cuContract = requestBody?.creditUnion?.contractNumber;
        let firstSearch = partnerContract;
        let secondSearch = cuContract;
        let firstLogstring: string = 'Partner Organization Search Response';
        let secondLogstring: string = 'Credit Union Organization Search Response';
if (undefined !== partnerContract && partnerContract !== null && partnerContract.length
            if(
                undefined !== process.env.USE_CREDIT_UNION_AS_COBRAND_UI_LIST &&
                process.env.USE_CREDIT_UNION_AS_COBRAND_UI_LIST !== null
            } {
process.env.USE_CREDIT_UNION_AS_COBRAND_UI_LIST.split(',').every((contractNumber) => {
                    if (contractNumber.length > 0 && partnerContract === contractNumber) {
                         [firstSearch, secondSearch] = [secondSearch, firstSearch];
                         [firstLogstring, secondLogstring] = [secondLogstring, firstLogstring];
                        return false;
                    }
                    return true;
                });
            }
        }

        let orgInfo: any;
        if (undefined !== firstSearch && firstSearch !== null && firstSearch.length > 0) {
            orgInfo = await ipaApiclient.getorgInfo(corrId, firstSearch);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingContractNumber, firstSearch);
            insuranceApp.coBrandingContractNumber = firstSearch;
            logger.info(firstLogstring, { correlationId: corrId, firstSearch, orgInfo );
} else if (undefined !== secondSearch && secondSearch !== null && secondSearch.length >
            orgInfo = await ipaApiclient.getorgInfo(corrId, secondSearch);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingContractNumber, secondSearch);
            insuranceApp.coBrandingContractNumber = secondSearch;
            logger.info(secondLogstring, { correlationId: corrId, secondSearch, orgInfo );
        else {
logger.info('No Partner or Credit Union Provided, did not populate Co-Branding information',{
                correlationId: corrId,
            });
        }

        if (undefined !== orgInfo) {
            if (undefined !== orgInfo.marketingName) {
this.setMapValue(dataFieldsMap, dfi.CoBrandingMarketingName, orgInfo.marketingName);
                insuranceApp.coBrandingDisplayName = orgInfo?.marketingName;
            } else if (undefined === orgInfo.operationalName) {
                this.setMapValue(dataFieldsMap, dfi.CoBrandingMarketingName, orgInfo.legalName);
                insuranceApp.coBrandingDisplayName = orgInfo?.operationalName;
            else {
this.setMapValue(dataFieldsMap, dfi.CoBrandingMarketingName, orgInfo.operationalName):
                insuranceApp.coBrandingDisplayName = orgInfo?.operationalName;
            }
this.setMapValue(dataFieldsMap, dfi.CoBrandingOrgNumber, orgInfo?.organizationNumber);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingLegalName, orgInfo?.legalName);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingwebSite, orgInfo?.webAddress);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingPhone, orgInfo?.phoneNumber);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingAddrLine1, orgInfo?.mailPrimaryLine);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingAddrCity, orgInfo?.mailCity);
this.setMapValue(dataFieldsMap, dfi.CoBrandingAddrState, orgInfo?.mailstateAbbreviation);
            this.setMapValue(dataFieldsMap, dfi.CoBrandingAddrZip, orgInfo?.mailZip);

            insuranceApp.coBrandingInfoJSON = JSON.stringify(orgInfo);
        }
    }

    private getBeneField(fieldValue: any): any {
        if (undefined !== fieldValue && fieldValue.length > 0) {
            return fieldValue;
        }
        return undefined;
    }

    /**
* Clears (marks as incomplete) all segments after the auth section when voice signatureneeds to be re-recorded.
     * This ensures users must re-fill all segments after re-recording their voice signature.
     >
       @param requestContext - The request context containing schema and tenant info
       @param insuranceApp - The insurance application
       @param segments - Array of all segments for this application
       @param corrId - Correlation ID for logging
      @param logData - Additional log data
     * @returns Promise that resolves when segments are cleared
     */
    public clearSegmentsAfterAuthSection = async (
        requestContext: RequestContext,
        insuranceApp: InsuranceApplication,
        segments: InsuranceSegment[].
        corrId: string,
        logData: LogData = {}
    ): Promise<void> => {
        try {
// Find the auth section number (section containing SEGMENT-AUTHORIZATION or SEGMENT-VOICE-SIGNATURE)
            const authSegment = segments.find(
(seg) => seg.segmentCode === 'SEGMENT-AUTHORIZATION' I seg.SegmentCode ==='SEGMENT-VOICE-SIGNATURE'
            };

            if (!authSegment){
                logger.info('No auth segment found, skipping segment clearing', {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                      ..logData,
                });
                return;
            }

            const authSectionNumber = authSegment.sectionNumber;
            const authSegmentNumber = authSegment.segmentNumber;

             // Find all segments after the auth segment (both completed and not completed).
            I/ This includes segments in the same section with a higher segmentNumber (e.g.
            // SEGMENT-HEALTH-QUESTIONS sitting in the same section as SEGMENT-VOICE-SIGNATURE)
            I/ as well as segments in any later section.
            // when resuming an AA application from a voice signature redirect, we need to clear
            // ALL segments after authorization, regardless of their completion status.
            const segmentsToclear = segments.filter(
                (seg)=>
                    seg.sectionNumber > authSectionNumber ll
(seg.sectionNumber === authSectionNumber && seg.segmentNumber > authSegmentNumber)
            };

            if (segmentsToclear.length === 0) {
                logger.info('No segments after auth section to clear', {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    authSectionNumber,
                       .logData,
                });
                return;
            }

logger.info('clearing segments after auth section for voice signature re-recording',{
                correlationId: corrId,
                insuranceAppId: insuranceApp.insuranceAppId,
                authSectionNumber,
                segmentsToClearCount: segmentsToclear.length,
                segmentCodes: segmentsToclear.map((s) => s.segmentCode).join(', '),
                    logData,
            });

            // Mark each segment as incomplete and unvisited so the user must re-fill them after
            I/ resuming from a voice signature redirect.
// IMPORTANT: segmentJsonObj.isComplete must be cleared in addition to segment.completed,
// because saveInsuranceAppSegments copies segmentJsonobj.isComplete back to segment.completed
// when saving - leaving segmentJsonobj un-updated would immediately revert this change.
            segmentsToclear.forEach((segment) => {
                segment.completed = false;
                segment.visited = false;

                if (segment.segmentJsonobj) {
                    segment.segmentJsonobj.isComplete = false;
                    segment.segmentJsonobj.visited = false;
// Keep segmentJSON in sync so the DB is persisted with the correct JSON state
                    segment.segmentJSON = JSON.stringify(segment.segmentJsonObj);
                }
            });

            // Update all segments in the database
await insuranceSegmentRepo.updateInsuranceSegmentsAsync(corrId, requestContext.schema, segmentsToclear);

// updateProgress is called before clearSegmentsAfterAuthSection in readInsuranceApp, so the
// already-built Progress object still shows cleared sections as isComplete:true. Patch the
// in-memory Progress items immediately so the response sent to the frontend (and the Progress
// JSON saved to the DB via the subsequent saveUpdates call) reflects the correct state.
            if (insuranceApp.Progress?.progressItemList)
                insuranceApp.Progress.progressItemList.forEach((progItem) => {
                    const itemSectionNumber = progItem.sectionNumber ?? O;
// Clear Progress items for sections AFTER the auth section (not including the auth section itself)
                    if (itemSectionNumber > authSectionNumber) {
                        progItem.isComplete = false;
                        progItem.progressSegmentsComplete = ;
                        if (Array.isArray(progItem.segments)) {
                            progItem.segments.forEach((seg) => {
                                seg.isComplete = false;
                            });
                        }
                    }
                });
                insuranceApp.progressJsoN = JSON.stringify(insuranceApp.Progress);
            }

            logger.info('Successfully cleared segments after auth section', {
                correlationId: corrId,
                insuranceAppId: insuranceApp.insuranceAppId,
                clearedCount: segmentsToclear.length,
                   logData,
            });
        } catch (err)
            logger.exception('ERRoR - Failed to clear segments after auth section', err, {
                correlationId: corrId,
                insuranceAppId: insuranceApp.insuranceAppId,
                errorMsg: err?.message,
                  .logData,
            });
              Don't throw - this is not a critical failure that should block the resume flow
        }
    };
}

export const insuranceAppService = new InsuranceAppService();
