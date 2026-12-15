class DataFieldInventory {
    public readonly FormCategory = 'FIELD-FORM-CATEGORY';

    public readonly ApplicationExperience = 'FIELD-APPLICATION-EXPERIENCE';

    public readonly RefererContractNumber = 'FIELD-CONTRACT-NUMBER';

    public readonly CoreProductMediaUrl = 'FIELD-PRODUCT-MEDIA-URL';

    public readonly FinalRatesSectionNumber = 'FIELD-FINAL-RATES-SECTION_NUMBER';

    public readonly FinalRatesSegmentNumber = 'FIELD-FINAL-RATES-SEGMENT-NUMBER';

    public readonly FinalRatesSubmit = 'FIELD-SUBMIT-FINAL-RATE';

    public readonly AudioRecordingAuth = 'FIELD-AUDIO-RECORD-AUTH';

    public readonly Gender = 'FIELD-GENDER';

    public readonly TobaccoUse = 'FIELD-TOBACCO-USE';

    public readonly LifeInsuranceServiceProvider = 'FIELD-INSURANCE-SERVICE-PROVIDER';

public readonly LifeInsuranceProductCode = 'FIELD-INSURANCE-PRODUCT-CODE'; // CAS ProductCode

public readonly LifeInsuranceProductName = 'FIELD-INSURANCE-PRODUCT-NAME'; // Core ProductName

    public readonly LifeInsuranceProductType = 'FIELD-INSURANCE-PRODUCT-TYPE';

    public readonly LifeInsurancePremiumAmount = 'FIELD-INSURANCE-PREMIUM-AMOUNT';

    public readonly LifeInsurancePremiumFrequency = 'FIELD-INSURANCE-PREMIUM-FREQUENCY';

    public readonly CreateDocuments = 'FIELD-CREATE-DOCUMENTS';

    public readonly ReviewInsuranceProductType = 'FIELD-INSURANCE-PRODUCT-TYPE';

public readonly LifeInsuranceProductCoverage = 'FIELD-INSURANCE-COVERAGE'; // Coverageamount being applied for

public readonly ProductMaxCoverage = 'FIELD-PRODUCT-MAX-COVERAGE'; // Maximum coverageavailable for Product

public readonly LifeInsuranceProductMaxCoverage = 'FIELD-INSURANCE-MAX-COVERAGE'; //Maximum coverage still available for this applicant, if known

    public readonly CoverageAdjustApproval = 'FIELD-COVERAGE-ADJUST-APPROVAL';

    public readonly AdjustedCoverage = 'FIELD-ADJUSTED-COVERAGE';

    public readonly AdjustedCoverageMonthlyPremium = 'FIELD-ADJUSTED-COVERAGE-MONTHLY-PREMIUM';

public readonly LifeInsuranceProductMinCoverage = 'FIELD-INSURANCE-MIN-COVERAGE'; //Minimum coverage for this application

    public readonly LifeInsuranceStartRequest = 'FIELD-INSURANCE-START-REQUEST-PAYLOAD';

    public readonly CollectCitizenship = 'FIELD-COLLECT-CITIZENSHIP';

    public readonly LifeInsuranceStartQuoteOptions = 'FIELD-INSURANCE-START-QUOTE-OPTIONS';

public readonly FirstBillingDateOptions = 'FIELD-FIRST-PAYMENT-DATE-OPTIONS'; // FirstPayment Date - options for ACH

public readonly FirstBillingDateOptionsCard = 'FIELD-FIRST-PAYMENT-DATE-OPTIONS-CARD'; //First Payment Date - options for Credit Card

    public readonly BillingFinancialInstitution = 'FIELD-PAYMENT-FINANCIAL-INSTITUTION';

    public readonly UsesRawHealthQuestions = 'FIELD-USES-RAW-HEALTH-QUESTIONS';

public readonly HealthQuestionsLocked = 'FIELD-HEALTH-QUESTIONS-LOCKED'; // set to "true"when Underwriting Status is no longer "Incomplete"

public readonly IdentityInfoLocked = 'FIELD-IDENTITY-INFO-LOCKED'; // set to "true" whenInsured (Research) Status is no longer "Incomplete"

    public readonly LifeInsuranceAppId = 'FIELD-EXT-INSURANCE-APP-ID'; // Life App ID in CAS

public readonly LifeInsuranceAppStatus = 'FIELD-EXT-INSURANCE-APP-STATUs'; // [ InProgress,Pending, Approved, Declined, Abandoned, Closed J

public readonly LifeInsuranceAppSubStatus = 'FIELD-EXT-INSURANCE-APP-SUB-STATUS'; // [InProgress, ProductQuoteInfoFailed, Pending, Approved, RxDecline, AppInfoDecline, RxAndAppInfoDecline,
// HpiqDecline, HpiqAndAppInfoDecline, Abandoned, SuspectedFraud, IdVerification, CoverageMaxedout, PriorApplication,
//  ApplicantNotInsured, InvalidAchorCreditCard, OutsideAgeLimits, InvalidAgeForCoverageLimit, InvalidOwner, Submitted J

public readonly LifeInsuranceAppUnderwritingStatus = 'FIELD-EXT-INSURANCE-APP-UNDERWRITING-STATUs'; // [ Incomplete, Pending, Approved, Declined, Closed ]

public readonly LifeInsuranceAppApprovedUnderwritingClass = 'FIELD-INSURANCE-APPROVED-UNDERWRITING-CLASS'; // underwriting class assigned by CAS [ Standard, Preferred ]

public readonly LifeInsuranceAppBillingStatus = 'FIELD-EXT-INSURANCE-APP-BILLING-STATUS';// [ Incomplete, Verified, Rejected ]

public readonly LifeInsuranceAppInsuredStatus = 'FIELD-EXT-INSURANCE-APP-INSURED-STATUS';// (Changed to research.status in CAs)
// [ Incomplete, Approved, SuspectedFraudBadActor, SuspectedFraudIdentityVerification,MaxCoverageReached, RequestedCoverageOverMax J

public readonly FailedBillingVerificationAttempts = 'FIELD-FAILED-BILLING-VERIFY-ATTEMPTS';// ACH Verification Failure attempt count, reported by CAs

public readonly ContactInfoBadActorAttempts = 'FIELD-CONTACT-INFO-BAD-ACTOR-ATTEMPTS'; //Number of attempts to submit contact info segment under potential bad actor conditions

    public readonly BillingAuthorization = 'FIELD-BILLING-AUTHORIZATION';

    public readonly BillingMethod = 'FIELD-BILLING-METHOD'; // "ACH", "CreditCard"

    public readonly BillingFrequency = 'FIELD-BILLING-FREQUENCY'; // "Monthly", "Quarterly",

public readonly BillingAmount = 'FIELD-BILLING-AMOUNT'; // premium amount for primary insurance only, does not include any riders or card/manual-billing sur charges

public readonly PaymentAmountFreg = 'FIELD-PAYMENT-AMOUNT-FREQUENCY'; // combination ofamount & Frequency for primary insurance only, does not include any riders or card/manual-billing sur charges, format looks like $??.?? Monthly

public readonly BasePremiumAmountFreg = 'FIELD-BASE-PREMIUM-AMOUNT-FREQUENCY'; // Only BasePremium amount

public readonly EnteredBillingAccountNumber = 'FIELD-PAYMENT-ACCOUNT-NUMBER'; // field usedin form

    public readonly EncryptedBillingAccountNumber = 'FIELD-ENCRYPTED-PAYMENT-ACCOUNT-NUMBER';

    public readonly BillingAccountNumberMasked = 'FIELD-PAYMENT-ACCOUNT-NUMBER-MASKED';

    public readonly BillingAchRoutingNumber = 'FIELD-PAYMENT-ROUTING-NUMBER';

    public readonly BillingPaymentDate = 'FIELD-PAYMENT-DATE';

public readonly BillingSource = 'FIELD-PAYMENT-SOURCE'; // "CHECKING", "SAVINGS", "CREDIT-CARD"

    public readonly BillingCoverageStartDate = 'FIELD-DISPLAY-COVERAGE-START-DATE';

    public readonly BillingDisplayCoverageStartDate = 'FIELD-DISPLAY-COVERAGE-START-DATE';

    public readonly BillingDisplayFrequency = 'FIELD-DISPLAY-BILLING-FREQUENCY';

    public readonly BillingDisplayNextBillDate = 'FIELD-DISPLAY-NEXT-BILLING-DATE';

    public readonly CoverageAdjustmentApproval = 'FIELD-COVERAGE-ADJUST-APPROVAL';

    public readonly TermsAuthorization = 'FIELD-ELECTRONIC-TERMS-AUTHORIZATION';

    public readonly TermsPrivacyPolicy = 'FIELD-ELECTRONIC-TERMS-PRIVACY-POLICY';

    public readonly TermsDocumentsLink = 'FIELD-ELECTRONIC-TERMS-DOCUMENTS-LINK';

    public readonly TermsDocumentsConsent = 'FIELD-ELECTRONIC-TERMS-DOCUMENTS-CONSENT';

    public readonly InsuranceType = 'FIELD-INSURANCE-TYPE';

    public readonly DateOfBirth = 'FIELD-DATE-OF-BIRTH'; // applicant's date of birth YYYY-MM-DD

public readonly DateOfBirthFormatted = 'FIELD-DATE-OF-BIRTH-FORMATTED'; // applicant's dateof birth MM/DD/YYYY when displaying in the application (fieldType date-dob)

    public readonly ApplicantAge = 'FIELD-AGE-OF-APPLICANT';

public readonly QuoteDOB = 'FIELD-QUOTE-DOB'; // YYYY-MM-DD, usually the same as the DateofBirth, but not if the Payment Date selected will impact the age of the applicant at IssueDate of the policy

public readonly UsePaymentDateNewQuote = 'FIELD-USE-PAYMENT-DATE-NEW-QUOTE'; // set to"true" if application should use Payment Date resulting in new higher premium from quote

    public readonly PolicyNumber = 'FIELD-POLICY-NUMBER';

    public readonly PolicyStatus = 'FIELD-POLICY-STATUS';

    public readonly AppDocIdList = 'FIELD-APPLICATION-DOCUMENT-ID-LIST';

    public readonly ApplicantFirstName = 'FIELD-FIRST-NAME';

    public readonly ApplicantMiddleName = 'FIELD-MIDDLE-NAME';

    public readonly ApplicantLastName = 'FIELD-LAST-NAME';

    public readonly ApplicantSuffix = 'FIELD-SUFFIX';

    public readonly ApplicantFullName = 'FIELD-FULL-NAME';

    public readonly ApplicantSSN = 'FIELD-SSN';

    public readonly ApplicantEmail = 'FIELD-EMAIL-ADDRESS';

    public readonly ApplicantMiddleInitials = 'FIELD-MIDDLE-INITIALS';

    public readonly ApplicantPhoneHome = 'FIELD-HOME-PHONE';

    public readonly ApplicantPhoneCell = 'FIELD-CELL-PHONE'; // not used

    public readonly ApplicantMailingAddressLine1 = 'FIELD-MAIL-ADDR-LINE1';

    public readonly ApplicantMailingAddressLine2 = 'FIELD-MAIL-ADDR-LINE2';

    public readonly ApplicantMailingAddressLine3 = 'FIELD-MAIL-ADDR-LINE3';

    public readonly ApplicantMailingAddressCity = 'FIELD-MAIL-ADDR-CITY';

    public readonly ApplicantMailingAddressState = 'FIELD-MAIL-ADDR-STATE';

    public readonly ApplicantMailingAddressZipCode = 'FIELD-MAIL-ADDR-ZIP-CODE';

    public readonly ApplicantCurrentAddressLine1 = 'FIELD-CURR-ADDR-LINE1';

    public readonly ApplicantCurrentAddressLine2 = 'FIELD-CURR-ADDR-LINE2';

    public readonly ApplicantCurrentAddressLine3 = 'FIELD-CURR-ADDR-LINE3';

    public readonly ApplicantCurrentAddressCity = 'FIELD-CURR-ADDR-CITY';

    public readonly ApplicantCurrentAddressState = 'FIELD-CURR-ADDR-STATE';

    public readonly ApplicantCurrentAddressZipCode = 'FIELD-CURR-ADDR-ZIP-CODE';

    public readonly ApplicantCurrentAddressCountry = 'FIELD-CURR-ADDR-COUNTRY';

    public readonly ApplicantCitizenship = 'FIELD-CITIZENSHIP'

    public readonly AutoPremiumLoanProvision = 'FIELD-AUTO-PREMIUM-LOAN-PROVISION';

    public readonly ExistingCoverageCheck = 'FIELD-EXISTING-COVERAGE-CHECK';

    public readonly ApplicantCertification = 'FIELD-APPLICANT-CERTIFICATION';

    public readonly PrescriptionPermission = 'FIELD-PRESCRIPTION-PERMISSION';

    /**
     * The marketing name for a given rider. This field *cannot* be used on it's
     * own; you must provide a -{num} suffix as well to indicate which rider
     * that is named by this field, for example:
     * - FIELD-RIDER-NAME-1
     * - FIELD-RIDER-NAME-2
     >
     * See the CAs team for possible riders and their name.
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderName = (id: number): string => `FIELD-RIDER-NAME-${id}`;

    /**
     * The product code for a given rider. This field *cannot* be used on it's
     * own; you must provide a -{num} suffix as well to indicate which rider
     * this product code applies to, for example:
      - FIELD-RIDER-PRODUCT-CODE-1
     * - FIELD-RIDER-PRODUCT-CODE-2
     >
     * See the CAs team for possible product codes for Riders.
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderProductCode = (id: number): string => `FIELD-RIDER-PRODUCT-CODE-${id}`;

    /**
     * The coverage amount for a given rider. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * rider this coverage amount applies to, for example:
     * - FIELD-RIDER-COVERAGE-1
     * - FIELD-RIDER-COVERAGE-2
     >
     * The coverage amount is a number.
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderCoverage = (id: number): string => `FIELD-RIDER-COVERAGE-${id}`;

    /**
     * The premium amount for a given rider. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * rider this premium amount applies to, for example:
     * - FIELD-RIDER-PREMIUM-1
      - FIELD-RIDER-PREMIUM-2
     >
     * The premium amount is a dollar amount string, preceded with "$" (Ex:
     * $4.00).
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderPremium = (id: number): string => `FIELD-RIDER-PREMIUM-${id}`;

    /**
     * The field that indicates that a rider has been selected. This field
     * *cannot* be used on it's own; you must provide a -{num} suffix as well to
     * indicate which rider has or has not been selected, for example:
     * - FIELD-RIDER-SELECTED-1
     * - FIELD-RIDER-SELECTED-2
     >
     * The possible values are "true", "false", or "".
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly RiderSelected = (id: number): string => `FIELD-RIDER-SELECTED-${id}`;

    /**
     * The field contains the premium amount and the frequency separated by a
      * space. This field *cannot* be used on it's own; you must provide a -{num}
     * suffix as well to indicate which rider payment amount frequency we are
     * talking about. For example:
     * - FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-1
     * - FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-2
     >
     * The format looks like $??.?? Monthly
     */
    // eslint-disable-next-line class-methods-use-this
public readonly RiderPaymentAmountFreq = (id: number): string => `FIELD-RIDER-PAYMENT-AMOUNT-FREQUENCY-${id}`;

    public readonly StartAppUrlSuccessRedirect = 'FIELD-START-APP-URL-SUCCESS-REDIRECT';

    public readonly StartAppUrlDeclineRedirect = 'FIELD-START-APP-URL-DECLINE-REDIRECT';

    public readonly StartAppUrlStartOver = 'FIELD-START-APP-URL-START-OVER';

    public readonly StartAppUrlSource = 'FIELD-START-APP-URL-SOURCE';

    public readonly StartAppUrlCancel = 'FIELD-START-APP-URL-CANCEL';

    public readonly StartAppUrlPrescriptionDecline = 'FIELD-START-APP-URL-PRESCRIPTION-DECLINE';

    public readonly StartAppPhoneHeader = 'FIELD-START-APP-PHONE-HEADER';

    public readonly StartAppPhoneContact = 'FIELD-START-APP-PHONE-CONTACT';

    public readonly StartAppPhoneConfirm = 'FIELD-START-APP-PHONE-CONFIRM';

    public readonly StartAppPhoneDecline = 'FIELD-START-APP-PHONE-DECLINE';

    public readonly StartAppWebUserId = 'FIELD-START-APP-WEB-USER-ID';

    public readonly StartAppWebSessionId = 'FIELD-START-APP-WEB-SESSION-ID';

    public readonly StartAppWebABTesting = 'FIELD-START-APP-WEB-A-B-TESTING';

    public readonly StartAppWebDeviceId = 'FIELD-START-APP-WEB-DEVICE-ID';

    public readonly StartAppCrmQuoteId = 'FIELD-START-APP-CRM-QUOTE-ID';

    public readonly StartAppPartnerCode = 'FIELD-START-APP-PARTNER-CODE';

    public readonly StartAppPartnerContractNumber = 'FIELD-START-APP-PARTNER-CONTRACT-NUMBER';

    public readonly StartAppPartnerOrgNumber = 'FIELD-START-APP-PARTNER-ORG-NUMBER';

    public readonly StartAppPartnerOrgName = 'FIELD-START-APP-PARTNER-ORG-NAME';

    public readonly StartAppPartnerOrgType = 'FIELD-START-APP-PARTNER-ORG-TYPE';

    public readonly StartAppCUCode = 'FIELD-START-APP-CU-CODE';

    public readonly StartAppCUContractNumber = 'FIELD-START-APP-CU-CONTRACT-NUMBER';

    public readonly StartAppCUOrgNumber = 'FIELD-START-APP-CU-ORG-NUMBER'

    public readonly StartAppAnalyticsSource = 'FIELD-START-APP-ANALYTICS-SOURCE';

    public readonly StartAppAnalyticsMedia = 'FIELD-START-APP-ANALYTICS-MEDIA';

    public readonly StartAppAnalyticsCampaign = 'FIELD-START-APP-ANALYTICS-CAMPAIGN';

    public readonly StartAppAnalyticsContent = 'FIELD-START-APP-ANALYTICS-CONTENT';

    public readonly StartAppAnalyticsKeyword = 'FIELD-START-APP-ANALYTICS-KEYWORD';

public readonly StartAppChannel = 'FIELD-START-APP-CHANNEL'; // [ Web, Phone, ConsumerSalesvVSign, ConsumerSalesESign J

public readonly StartAppBestTimeToCall = 'FIELD-START-APP-BEST-TIME-TO-CALL'; // [ Morning,Afternoon, Evening, AM, PM J

public readonly StartAppUnderwritingClass = 'FIELD-START-APP-UNDERWRITING-CLASS'; //underwriting class passed in at start of application [ standard, StandardTobacco, StandardNonTobacco J

    public readonly StartAppAgentId = 'FIELD-START-APP-AGENT-ID';

    public readonly StartAppOfferAgentId = 'FIELD-START-APP-OFFER-AGENT-ID';

    public readonly StartAppExternalTrackingId = 'FIELD-START-APP-EXT-TRACKING-ID';

    public readonly StartAppApplicationSource = 'FIELD-START-APP-APPLICATION-SOURCE';

    public readonly StartAppAgentSite = 'FIELD-START-APP-AGENT-SITE';

    public readonly StartAppMarketingSequenceNumber = 'FIELD-START-APP-MARKETING-SEQ-NUM';

public readonly StartAppReplacementIndicator = 'FIELD-START-APP-REPLACEMENT-IND'; // ["true","false"]

    public readonly CoBrandingContractNumber = 'FIELD-COBRANDING-CONTRACT-NUMBER';

    public readonly CoBrandingOrgNumber = 'FIELD-COBRANDING-ORGANIZATION-NUMBER';

    public readonly CoBrandingMarketingName = 'FIELD-COBRANDING-MARKETING-NAME';

    public readonly CoBrandingLegalName = 'FIELD-COBRANDING-LEGAL-NAME'

    public readonly CoBrandingWebSite = 'FIELD-COBRANDING-WEB-SITE';

    public readonly CoBrandingPhone = 'FIELD-COBRANDING-PHONE';

    public readonly CoBrandingAddrLine1 = 'FIELD-COBRANDING-ADDR-LINE-1';

    public readonly CoBrandingAddrCity = 'FIELD-COBRANDING-ADDR-CITY';

    public readonly CoBrandingAddrState = 'FIELD-COBRANDING-ADDR-STATE';

    public readonly CoBrandingAddrZip = 'FIELD-COBRANDING-ADDR-ZIP';

public readonly CreditCardPaymentFirstName = 'FIELD-PAYMENT-CC-FIRST-NAME'; // all of "nameon card" before last " " separator

public readonly CreditCardPaymentLastName = 'FIELD-PAYMENT-CC-LAST-NAME'; // last part of"name on card" after last " " separator

public readonly CreditCardPaymentNameOnCard = 'FIELD-PAYMENT-CC-NAME-ON-CARD'; // full"name on card" provided by user

    public readonly CreditCardPaymentMaskedNumber = 'FIELD-PAYMENT-CC-MASKED-NUMBER';

    public readonly CreditCardPaymentExpirationDate = 'FIELD-PAYMENT-CC-EXPIRATION-DATE';

    public readonly CreditCardPaymentCardType = 'FIELD-PAYMENT-CC-CARD-TYPE';

    public readonly CreditCardPaymentUid = 'FIELD-PAYMENT-CC-UID';

public readonly CreditCardPaymentCustomerReferenceNumber = 'FIELD-PAYMENT-CC-CUSTOMER-REF-NUMBER'; // payment token

public readonly CreditCardPaymentEncryptedReferenceNumber = 'FIELD-PAYMENT-CC-ENCRYPTED-REF-NUMBER'; // TruStage encrypted payment token

    public readonly CreditCardPaymentTransactionGuid = 'FIELD-PAYMENT-CC-TRANSACTION-GUID';

    public readonly CreditCardPaymentTokenId = 'FIELD-PAYMENT-CC-TOKEN-ID';

    public readonly CreditCardMaxAttempts = 'FIELD-MAX-CARD-ATTEMPTS';

    public readonly RxAuthLink = 'FIELD-PRESCRIPTION-RECORD-AUTH';

    public readonly DisplayBannerUpcomingBirthday = 'DISPLAY-BANNER-UPCOMING-BIRTHDAY';

    public readonly TAWLEditCoverageAmount = 'FIELD-TAWL-EDIT-COVERAGE-AMOUNT';

public readonly ShowStoliQuestions = 'FIELD-STOLI-QUEsTIONS'; // show stoli questions instate disclosure section

    public readonly AgeOver65 = 'FIELD-AGE-OVER-65'; // true when applicant is over 65

public readonly BuyersGuideState = 'FIELD-BUYERS-GUIDE-STATE'; // true when state (CA, GA,IL, WA, wI) requires buyer's guide for age >= 65

    public readonly IsCAState = 'FIELD-IS-CA-STATE'; // true when state is California

    public readonly IsGAState = 'FIELD-IS-GA-STATE'; // true when state is Georgia

    public readonly IsILWAWIState = 'FIELD-IS-ILWAWI-STATE'; // true when state is IL, WA, or WI

    public readonly IsMEState = 'FIELD-IS-ME-STATE'; / true when state is Maine

    public readonly IsPAState = 'FIELD-IS-PA-STATE'; // true when state is Pennsylvania

public readonly AdboDisclosureConsent = 'FIELD-ADBO-DISCLOSURE-CONSENT'; // email deliveryconsent for ADBo states

public readonly PaDisclosureConsent = 'FIELD-PA-DISCLOSURE-CONSENT'; // email deliveryconsent for PA state

public readonly MeBuyersGuideDisclosureConsent = 'FIELD-ME-BUYERS-GUIDE-DISCLOSURE-CONSENT'; // email delivery consent for ME state

public readonly AppReviewEmailDeliveryAddress = 'FIELD-APPREVIEW-EMAIL-DELIVERY-ADDRESS';// email address the application PDF is delivered to for app review

public readonly BuyersGuideDisclosure = 'FIELD-BUYERS-GUIDE-DISCLOSURE'; // buyer's guideinternet access consent for CA, GA, IL, WA, WI states

    public readonly ShowVerifyDetails = 'FIELD-VERIFY-DETAILS'; // show verify details section

    public readonly StoliQuestion1 = 'FIELD-STOLI-QUESTION-1';

    public readonly StoliQuestion2 = 'FIELD-STOLI-QUESTION-2';

    public readonly StoliQuestion3 = 'FIELD-STOLI-QUESTION-3';

    public readonly ReplacementNoticeAcknowledgement = 'FIELD-REPLACEMENT-NOTICE-FLORIDA'; //

    public readonly NaicExistingInsurance = 'FIELD-NAIC-EXISTING-INSURANCE';

    public readonly NaicNoticeDelivery = 'FIELD-NAIC-NOTICE-DELIVERY';

    public readonly NaicDiscontinuingQuestion = 'FIELD-NAIC-DISCONTINUING-QUESTION';

    public readonly NaicFundsQuestion = 'FIELD-NAIC-FUNDS-QUESTION';

    public readonly NonNaicExistingInsurance = 'FIELD-NON-NAIC-EXISTING-INSURANCE'

    public readonly NonNaicDiscontinuingQuestion = 'FIELD-NON-NAIC-DISCONTINUING-QUEsTION';

    public readonly NonNaicFundsQuestion = 'FIELD-NON-NAIC-FUNDS-QUESTION';

    /**
     * The checkbox that indicates whether the consumer knows their surrender
     * value or not. Needed for wyoming policies. This field *cannot* be used on
     * it's own; you must provide a -{num} suffix as well to indicate which
     * existing policy this amount applies to, for example:
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-1
      - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-2
     >
     * The three possible values for this field are "true", "false", or
     * "unknown"
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly ExistingCoverageSurrenderCharge = (id: number): string =>
         `FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-WYOMING-${id}`;

    /**
     * The amount surrendered from an existing policy for this new policy.
     * Needed for wyoming policies. This field *cannot* be used on it's own; you
     * must provide a -{num} suffix as well to indicate which existing policy
     * this amount applies to, for example:
     * - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-1
       - FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-2
     */
    // eslint-disable-next-line class-methods-use-this
    public readonly ExistingCoverageSurrenderChargeAmount = (id: number): string =>
         `FIELD-EXISTING-COVERAGE-SURRENDER-CHARGE-AMOUNT-WYOMING-${id}`

    /**
     * The voice signature field that stores the access number. Used as part of
     * the agent vsign flow. This is the phone number we will call!
     */
    public readonly VoiceSignatureAccessNumber = 'FIELD-AUTH-ACCESS-NUMBER';

    /**
     * The voice signature field that stores the access code. Used as a part of
     * the agent vsign flow. This is the code that we will enter as part of the
     * phone call.
     */
    public readonly VoiceSignatureAccessCode = 'FIELD-AUTH-ACCESS-CODE'

    /**
     * The voice signature field that stores the ID. Used as a part of
     * the agent vsign flow. This is the ID that was returned to us from the
     * voice signature API.
     */
    public readonly VoiceSignatureID = 'FIELD-AUTH-ID';

    /**
     * The voice signature field that stores the voice session status. Used as a part of
     * the agent vsign flow. This is the status of the current session.
     */
    public readonly VoiceSignatureStatus = 'FIELD-AUTH-STATUS';

    /**
* The voice signature field that stores the voice session curerrent status. Used as a partof
     * the agent vsign flow. This is the status of the current session.
     */
    public readonly VoiceSignatureCallbackStatus = 'FIELD-AUTH-CALLBACK-STATUS';

    /**
     * The privacy notice field on the voice signature ending page.
     */
    public readonly VoiceSignaturePrivacyNotice = 'FIELD-PRIVACY-NOTICE';

    /**
     * The initial disclosure field on the voice signature ending page.
     */
    public readonly VoiceSignatureInitialDisclosure = 'FIELD-DISCLOSURES-VOICE-SIGNATURE'

    /**
     * The signature field on the voice signature ending page.
     */
    public readonly VoiceSignatureSignature = 'FIELD-SIGNATURE';

    /**
     * The replacement questions field on the voice signature ending page.
     * Displays dynamic replacement notice text based on NAIC/Non-NAIC state and answers.
     */
    public readonly ReplacementQuestions = 'FIELD-REPLACEMENT-QUESTIONS';
}

export const dataFieldInventory = new DataFieldInventory();
