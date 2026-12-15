import { param } from 'express-validator';

class InsuranceAppIdParamValidator {
    private readonly targetId: string;

    constructor(paramkey?: string) {
        this.targetId = paramKey ?? 'insuranceAppId';
    }

    public validate = () => {
        return [
            param(this.targetId)
                .not()
                .isEmpty()
.withMessage('insuranceAppId:ERR_INSURANCE_APP_ID_REQUIRED:insuranceAppIdparameter is required.')
                .bail()
                .isUUID()
.withMessage('insuranceAppId:ERR_INSURANCE_APP_ID_WRONG_TYPE:insuranceAppIdparameter must be a UUID.'),
        ];
    };
}

export const insuranceAppIdParamValidator = new InsuranceAppIdParamValidator();
export const redirectIdParamValidator = new InsuranceAppIdParamValidator('redirectId');
