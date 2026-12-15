import type { BannerNotification } from './BannerNotification.js';
import { ModalInformation } from './ModalInformation.js';

export class ExternalApplication {
// application metadata fields, provided for general processing decisions and display inheaders/footers/etc as needed
    public appId: string;

public appstatus: string = null; // "InProgress", "Pending", "Approved","closed", "Declined"

public appSubstatus: string = null; // "InProgress", "Pending","ApplicantNotInsured", "Approved","Submitted","PriorApplication","AppInfoDecline"

    public underwritingstatus: string = null; // "Incomplete", "Pending", "Approved","Declined"

    public billingstatus: string = null; // "Incomplete", "Verified"

    public insuredstatus: string = null; // "Incomplete", "Approved"

    public isFirstMonthPaymentOneDollar: boolean = false;

    public coverageAmount: string = null;

    public premiumAmount: string = '??.??';

public paymentFrequency: string = 'Monthly'; // "Monthly", "Quarterly", "Semiannual", "Annual"

    public insuredFirstName: string = null;

    public insuredFullName: string = null;

// URLs, from core product spec, unless override values were provided when starting theapplication
public urlSuccessRedirect: string = null; // URL to redirect user's browser to when theapplication is successful.

public urlDeclineRedirect: string = null; // URL to redirect the user's browser to if theapplication is declined.

public urlstartover: string = null; // URL to redirect user's browser to in order to startover creating a new application.

    public urlSource: string = null; // URL to redirect the user's browser back to if they hit

public urlPrescriptionDecline: string = null; // URl to redirect the user's browser to ifthey do not give permission to check prescriptions, or to cancel the application.

// phone numbers, from core product spec, unless override values were provided when starting the application
public phoneHeader: string = null; // Phone Number displayed in the web page header of allpages except Confirmation and Decline pages.

public phoneContact: string = null; // Phone Number provided to the consumer to Contact forpartial coverage scenarios, or maxed out coverage.

public phoneConfirm: string = null; // Phone Number displayed in header on Confirmation webpage.

public phoneDecline: string = null; // Phone Number provided to the consumer to contactTruStage on Instant Decline, or Rx Decline page headers.

// partner info fields, only set if a Partner or cu contract number was specified whenstarting the application
    public partnerContractNumber?: string;

public partnerLogourl?: string; //https://trustageimagesdo1.azureedge.net/logo/[contractNumber].png may return no data if we donot have logo for partner

public partnerMarketingName?: string; // or Operational or Legal name, if marketing oroperational name not provided

    public partnerLegalName?: string;

    public partnerWebsite?: string; // for use if logo/name should link out to site

    public partnerPhone?: string;

    public partnerAddrLine1?: string;

    public partnerAddrCity?: string:

    public partnerAddrState?: string;

    public partnerAddrZip?: string;

    // banners for the FE to display for the current segment
    public banners?: BannerNotification[];

    public modals?: ModalInformation[];
}
