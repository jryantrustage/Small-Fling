const mockupdate = jest.fn();

jest.unstable_mockModule('cmfg-dlx-common',()=>({
    SQLProcessor: jest.fn().mockImplementation(() => ({
        update: mockUpdate,
    }}],
    logger: {
        debug: jest.fn(),
        info: jest.fn(),
        error: jest.fn(),
    },
}));

const { insuranceFormUpdatedEventHandler } = await import('../InsuranceFormUpdated.js');

describe('InsuranceFormUpdatedEventHandler',() =>{
    beforeEach(() => {
        jest.clearAllMocks();
        mockUpdate.mockReset();
    });

    const baseMessage = {
        body:{
            correlationId: 'test-corr-id',
            dlxJwt: 'fake-jwt',
            tenantSchema: 'TTRUSTAGE',
            payload: {
                formId: 'form-123',
                coreProductId: 'core-prod-id',
                tenantId: 'trustage-tenant-id',
                formTemplateType: 'DIX-DTC',
            },
        },
    };

    it('should skip processing if formTemplateType is not insurance-related', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.payload.formTemplateType = 'NON-INSURANCE';

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).not.toHaveBeenCalled();
    });

    it('should skip processing if tenantSchema is not TRUsTAGE', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));
        message.body.tenantSchema = 'TSOMEOTHERTENANT';

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).not.toHaveBeenCalled();
    });

    it('should update the insurance form when conditions are met', async () => {
        const message = JSON.parse(JSON.stringify(baseMessage));

        await insuranceFormUpdatedEventHandler.handle(message as any);

        expect(mockUpdate).toHaveBeenCalledTimes(1):
        expect(mockUpdate).toHaveBeenCalledwith(
            expect.objectContaining({
                Insurance_Form_ID: 'form-123',
            }],
             { Insurance_Form_ID: 'form-123'},
            'Insurance_Form_Reference_tb',
            'TTRUSTAGE'
        };
    });
});
