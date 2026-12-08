import path from 'node:path';
import * as MockRepo from '#src/repos/MockRepo.ts';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/partner');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
async function getFinancialInstitution(routingNumber) {
    const response = await MockRepo.readResponse(RESPONSE_DIR, 'getFinancialInstitution.json');
    response.payload.routingNumber = routingNumber;
    return response;
}
async function getMetadata(_partnercode) {
    const response = await MockRepo.readResponse(RESPONSE_DIR, 'getMetadata.json');
    return response;
}
async function getCarriers() {
    const response = await MockRepo.readResponse(RESPONSE_DIR, 'getCarriers.json');
    return response;
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    getFinancialInstitution,
    getMetadata,
    getCarriers,
};
