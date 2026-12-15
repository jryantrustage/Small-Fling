/* eslint-disable class-methods-use-this */
oo import type { PaymentsMetadataResponse } from 'ficus-integration-sdk';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import * as insuranceAppControllerUtils from './InsuranceAppControllerUtils.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { PaymentCollectionUrlRequest } from'../models/payment/PaymentCollectionUrlRequest.js';
import { insuranceAppUtils } from './InsuranceApputils.js';

class Paymentsutils {
    public creditCardDetailsToFields = (
        ccPaymentResp: PaymentsMetadataResponse
    ): Record<string, string> | undefined => {
        if (!ccPaymentResp){
            return undefined;
        }

        const {
            nameOnCard: billingName,
            maskedCardNumber,
            cardExpirationMonth: expMonth,
            cardExpirationYear: expYear,
            paymentUid: uid,
            transactionGuid: txnGuid,
            cardBrand: cardType,
            paymentToken: tokenId,
         + = ccPaymentResp;

if (!maskedCardNumber || !billingName || !expMonth || !expYear || !uid || !txnGuid l!tokenId || !cardType) {
            return undefined;
        }

        // truncate to max chars allowed by CAs
        const nameOnCard = billingName.slice(0, 30);
        const names = billingName.split(' ');
        const cnt = names.length;
        let lastName = '';
        let firstName = '';
        if (cnt > 0){
            lastName = names[cnt - 1];
            for (let idx = o; idx < cnt - 1; idx++) {
                firstName += `${names[idx]} `;
            }
            firstName = firstName.trim();
        }

        return
            [dfi.CreditCardPaymentNameOnCard]: nameOnCard,
            [dfi.CreditCardPaymentFirstName]: firstName,
            [dfi.CreditCardPaymentLastName]: lastName,
            [dfi.CreditCardPaymentMaskedNumber]: maskedCardNumber,
            [dfi.CreditCardPaymentExpirationDate]:`${expMonth}/${expYear}`,
            [dfi.CreditCardPaymentCardType]: cardType,
            [dfi.CreditCardPaymentUid]: uid,
            [dfi.CreditCardPaymentTransactionGuid]: txnGuid,
            [dfi.CreditCardPaymentCustomerReferenceNumber]: tokenId,
            [dfi.CreditCardPaymentTokenId]: tokenId,
        };
    };

    public updateAppFields = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        ccPaymentResp: PaymentsMetadataResponse
    ): Promise<Record<string, string> | undefined> => {
        const ccFields = this.creditCardDetailsToFields(ccPaymentResp);

        if(!ccFields){
            return undefined;
        }

        // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        Object.entries(ccFields).forEach((e) => {
            dataFieldsMap.set(e[o], new InsuranceAppDataValue(e[0], e[1]));
        });

        // reattach data fields to insurance application
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId,insuranceApp, dataFieldsMap);

await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, 'PaymentsUtils.updateAppFields');

        return ccFields;
    };

    public appDataToPmtsCollectionRequest = (
        corrId: string,
        insuranceApp: InsuranceApplication
    ): PaymentCollectionUrlRequest => {
        const { insuranceAppId  = insuranceApp;
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
let zipCode = insuranceAppUtils.getDataFieldValue(dfi.ApplicantCurrentAddressZipCode, dataFieldsMap);
        if(!zipCode){
zipCode = insuranceAppUtils.getDataFieldValue(dfi.ApplicantMailingAddressZipCode, dataFieldsMap);
        }
        return
            customerId: insuranceAppId,
            prefilledPaymentInfo: {
                address: {
                    zipCode: zipCode ?? undefined,
                },
            },
        };
    };
}

export const Paymentsutils = new Paymentsutils();
