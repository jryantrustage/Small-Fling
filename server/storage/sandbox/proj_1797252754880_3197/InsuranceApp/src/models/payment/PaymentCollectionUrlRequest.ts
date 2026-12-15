export interface PaymentCollectionUrlRequest
    customerId?: string;
    paymentMethod?: string;
    representative?: Representative;
    prefilledPaymentInfo?: PaymentInfo;
}

interface Representative {
    email?: string;
}

interface PaymentInfo {
    address?: Address;
    Contact?: Contact;
    name?: string;
}

interface Address {
    streetAddress?: string;
    city?: string;
    state?: string;
    zipCode?: string;
}

interface Contact {
    email?: string;
}
