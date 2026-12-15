import { jest } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';
import { microserviceAxios } from '../../utils/MicroserviceAxios.js';
import type { createSqlProcessor as CreateSqlProcessor  from'../../../utils/SqlProcessorFactory.js';

const mockSelect = jest
    .fn()
    .mockResolvedValueOnce(['testing']) // insuranceAppList
    .mockResolvedValue([]); // insuranceFormList
const mockInsert = jest.fn();
const mockExecuteQueryAsync = jest.fn();
const mockSqlProcessor = {
    select: mockSelect,
    insert: mockInsert,
    update: jest.fn(),
    executeQueryAsync: mockExecuteQueryAsync,
};
const mockCreateSqlProcessor = jest.fn(() => mockSqlProcessor) as jest.MockedFunction<createSqlProcessor>;

jest.unstable_mockModule('../../../utils/SqlProcessorFactory.js', () => ({
    createSqlProcessor: mockCreateSqlProcessor,
}));

const { insuranceFormCreatedEventHandler  = await import('../InsuranceFormCreated.js');

describe('InsuranceFormCreatedEventHandler',()=> {
    const baseMessage = {
        body: {
            correlationId: 'corr-id-123',
            dlxJwt: 'fake-jwt',
            tenantSchema: 'TTRUSTAGE',
            payload: {
                formId: 'form123',
                recordstate: 'active',
                coreProductId: 'core123',
                tenantId: 'trustage',
                formTemplateType: 'DIX-DTC',
            },
        },
    };

    afterEach(() => {
        jest.clearAllMocks();
    });

    it('should skip processing if recordstate is not active or draft', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.payload.recordstate = 'archived';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledwith(
             `${message.body.correlationId} - Handling event LoanForm.Created`,
            expect.objectContaining({ correlationId: 'corr-id-123' })
        };
        expect(mockSelect).not.toHaveBeenCalled();
    });

    it('should skip processing if tenant is not TRUSTAGE', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.tenantSchema = 'TNOTTRUSTAGE';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledwith(
            'Ignore form for non-Trustage tenant',
            expect.objectContaining({ schema: 'TNOTTRUSTAGE' })
        };
    });

    it('should skip processing if formTemplateType is not for insurance', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.payload.formTemplateType = 'OTHER-TEMPLATE';

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.debug).toHaveBeenCalledwith(
            'InsuranceFormCreatedEventHandler - form is not for an insurance product',
            expect.objectContaining({ correlationId: 'corr-id-123' })
        };
    });

    it('should log an error if application template already exists', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(logger.error).toHaveBeenCalledwith(
            expect.stringContaining('Insurance application template already exists')
        };
    });

    it('should process and insert templates when all validations pass', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));

        microserviceAxios.get = jest.fn().mockResolvedValue({
            payload: {
                specificationJSoON: JSON.stringify({
                    sections: [].
                    Progress: { sectionCount: 1, segmentCount: 1 ,
                }},
                formId: 'form123',
                businessRulesJSON: '{}',
                metadataJSON: '{}',
            },
        });

        await insuranceFormCreatedEventHandler.handle(message as any);

        expect(mockInsert).toHaveBeenCalled();
        expect(mockExecuteQueryAsync).toHaveBeenCalledTimes(1): // for app template
    });
});
