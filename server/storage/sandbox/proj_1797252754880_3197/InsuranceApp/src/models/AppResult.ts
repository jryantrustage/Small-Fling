/* eslint-disable max-classes-per-file */
export interface InputFieldError
    code: number;
    reason?: string; // optional text reason/meaning of code
    fieldCode?: string;
    fieldMessage?: string;
}

export class AppResult {
    public code: number; // remove after frontend updates

    public reason?: string; // optional text reason/meaning of code //remove?

    public redirect: boolean;

    public redirectUrl?: string:

    public bannerType?: string;

    public bannerDismissible?: boolean;

    public bannerTitle?: string:

    public bannerMessage?: string:

    public fieldCode?: string; // remove after frontend updates

    public fieldMessage?: string; // remove after frontend updates

    public failedAttempts?: string; // optional, only used when code = RC_BAD_ACH

    public inputFieldErrors?: InputFieldError[];

    constructor(code: number, reason?: string) {
        this.code = code;
        if (typeof reason !== 'undefined') {
            this.reason = reason;
        }
        this.redirect = false;
        this.inputFieldErrors = [];
    }

    public setBanner(
        type: string.
        dismissible: boolean,
        title: string,
        message: string.
        fieldCode?: string,
        fieldMessage?: string
    ) {
        this.bannerType = type;
        this.bannerDismissible = dismissible;
        this.bannerTitle = title;
        this.bannerMessage = message;
        if(fieldCode){
            this.fieldCode = fieldCode;
        }
        if(fieldMessage){
            this.fieldMessage = fieldMessage;
        }
    }

    public addInputFieldError(error: InputFieldError) {
        this.inputFieldErrors = [...this.inputFieldErrors, errorl;
    }
}

class BannerType {
    public readonly ERROR = 'Error';

    public readonly WARN = 'Warn';

    public readonly INF = 'Info';
}
export const bannerType = new BannerType();

class AppResultCode {
    public readonly RC_SYSTEM_FAIL = -200;

    public readonly RC_SYSTEM_UNAVAILABLE = -1;

    public readonly RC_SUCCESS = O;

    public readonly RC_PENDING = 10;

    public readonly RC_DECLINED = 100;

    public readonly RC_PRIOR_DECLINED = 110;

    public readonly RC_POTENTIAL_BAD_ACTOR = 120; // Used for most bad actor checks

public readonly RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION = 125; // used for the id verification step, which is the bad actor check but specifically Ideology (04/17/2026)

    public readonly RC_NOT_THE_INSURED = 130;

    public readonly RC_NO_RX_PERMISSION = 135;

    public readonly RC_NO_CONSENT = 136;

    public readonly RC_USER_CANCELED = 137;

    public readonly RC_USER_VOIDED = 138;

    public readonly RC_COVERAGE_MAX = 140;

    public readonly RC_UNDESIRED_COVERAGE = 145;

    public readonly RC_MAX_BILL_VERIFY = 150;

public readonly RC_NO_REPLACEMENT_IN_STATE = 160; // we currently cannot process"replacement" policies online for this product for the applicant's specified state of residence

    public readonly RC_STOLI_KNOCKOUT = 170;

    public readonly RC_RX_CHECK_FAIL = 200;

public readonly RC_BAD_DATA = 500; // CAS returned an HTTP 400 Bad Data response with amessage we do not typically look for or expect

    public readonly RC_CONFLICT = 501; // CAS returned an HTTP 409 Conflict response

public readonly RC_GATEwAY_TIMEOUT = 502; // Received an HTTP 504 Gateway Timeout responsefrom CAs (Life Systems may be down or unavailable)

public readonly RC_ZIP_MISMATCH = 510; // The Zip Code (Postal Code) provided does notmatch the State the application is for

public readonly RC_INVALID_EMAIL = 515; // The provided email address does not pass therules required for CAs to consider the email a valid address

public readonly RC_BAD_CARRIER = 520; // The Carrier name provided is not a known carrierand cannot be used

    public readonly RC_BAD_ACTOR_FAIL_1 = 530; // The provided applicant information failed a

public readonly RC_INVALID_SSN = 540; // The SSN provided does not pass the rules requiredto be considered a valid SsN

public readonly RC_INVALID_ADDR_FIRST_LINE = 541; // first line of address requires atleast 1 digit and 1 alpha character

public readonly RC_INVALID_ADDR_CHARACTERS = 542; // only characters allowed in addressare: alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens

public readonly RC_INVALID_PHONE_NUMBER = 543; // all digits in phone number cannot be thesame

public readonly RC_CAPTCHA_FAIL = 550; // The reCAPTCHA token provided did not pass validation and the user must try again

public readonly RC_INVALID_ESTATE_COUNT = 560; // There can only be one estate beneficiaryprovided.

public readonly RC_VOICE_SIGNATURE_UNAVAILABLE = 570; // We could not reach out to thevoice signature API itself.

public readonly RC_VOICE_VENDOR_UNAVAILABLE = 580; // The voice vendor (twilio) is unavailable.

public readonly RC_VOICE_RECORDING_NOT_FOUND = 590; // The voice recording id is not foundor cannot be retrieved from the voice recording system.

public readonly RC_VOICE_RECORDING_INCOMPLETE = 591; // A new voice session was started butno completed recording has been received yet.

public readonly RC_BAD_ROUTING_NUM = 600; // The provided routing number does not appear tobe assigned to a known financial institution

public readonly RC_BAD_ACH = 601; // The provided account number did not pass account verification and cannot be used

public readonly RC_INVALID_ACCOUNT_NO = 602; // The provided account number must be between4-17 digits and cannot be all 0's

    public readonly RC_PAY_DATE_NEW_PREMIUM = 701;

    public readonly RC_PAY_DATE_NOT_ELIGIBLE = 702;

    public readonly RC_PAY_DATE_MAX_COVERAGE = 703;

    public readonly RC_ADBO_KNOCKOUT = 175;
}
export const appResultCode = new AppResultCode();
