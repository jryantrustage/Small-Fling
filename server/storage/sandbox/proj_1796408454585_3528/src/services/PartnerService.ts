import path from 'node:path';

import type {
    CarriersResponse,
    FinancialInstitutionResponse,
    MetadataResponse,
} from '#src/entities/Partner/index.ts';
import * as MockRepo from '#src/repos/MockRepo.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/partner');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

async function getFinancialInstitution(
    routingNumber: string,
): Promise<FinancialInstitutionResponse> {
    const response = await MockRepo.readResponse<FinancialInstitutionResponse>(
        RESPONSE_DIR,
        'getFinancialInstitution.json',
    );
    response.payload.routingNumber = routingNumber;
    return response;
}

async function getMetadata(_partnercode: string): Promise<MetadataResponse> {
    const response = await MockRepo.readResponse<MetadataResponse>(
        RESPONSE_DIR,
        'getMetadata.json',
    );
    return response;
}

async function getCarriers(): Promise<CarriersResponse> {
    const response = await MockRepo.readResponse<CarriersResponse>(
        RESPONSE_DIR,
        'getCarriers.json',
    );
    return response;
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    getFinancialInstitution,
    getMetadata,
    getCarriers,
} as const;
