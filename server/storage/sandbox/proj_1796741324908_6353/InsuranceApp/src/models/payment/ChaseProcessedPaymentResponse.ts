export interface ChaseProviderResponseGateway
    procstatus: string;
    procstatusMessage: string;
    profileProcstatus: string;
    profileProcStatusMsg: string;
    approvalstatus: string;
    respCode: string;
    respCodeMessage: string;
    avsRespCode: string;
    cvvRespCode: string;
    authorizationCode: string;
    txRefNum: string;
    txRefIdx: string;
    respDateTime: string;
    hostRespCode: string;
    hostAVSRespCode: string;
    retryAttempCount: string;
    pymtBrandResponseCodeCategory: string;
    pymtBrandAuthResponseCode: string;
    customerRefNum: string;
    mitReceivedTransactionID: string;
    retryTrace: string;
    visaVbVRespCode: string;
    cardBrand: string;
}

export interface ChaseProviderResponse {
    txn_guid: string;
    token_id: string;
    tds_auth_status: string;
    gateway: ChaseProviderResponseGateway;
    status: string;
    status_code: string;
    status_message: string;
    gateway_code: string;
    gateway_message: string;
    uid: string;
    order_id: string;
    card_brand: string;
    billing_name: string;
    postal_code: string;
    mpan: string;
    exp_month: string;
    exp_year: string;
    total_amount: string;
}

export interface ChaseProcessedPaymentResponse
    paymentuid: string;
    transactionGuid: string;
    paymentToken: string;
    totalAmount: string;
    cardExpirationMonth: string;
    cardExpirationYear: string;
    nameOnCard: string;
    postalCode: string;
    customerReferenceNumber: string;
    maskedCardNumber: string;
    cardBrand: string;
    orderId: string;
    authstatus: string;
    paymentstatus: string;
    paymentStatusCode: string;
    paymentstatusMessage: string;
    provider: string;
    providerResponse: ChaseProviderResponse;
}
