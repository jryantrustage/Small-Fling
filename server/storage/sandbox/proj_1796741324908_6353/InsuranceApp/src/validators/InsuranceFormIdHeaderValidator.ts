/* eslint-disable class-methods-use-this */
import { header } from 'express-validator';

class InsuranceFormIdHeaderValidator {
    public validate = () => {
        return [
            header('X-INSURANCE-FORM-ID')
                .not()
                .isEmpty()
                .withMessage(
'X-INSURANCE-FORM-ID: ERR_INSURANCE_FORM_ID_REQUIRED:X-INSURANCE-FORM-ID header with valid Insurance Form ID is required'
                }
                .bail()
                .isUUID()
                .withMessage(
'X-INSURANCE-FORM-ID: ERR_INSURANCE_FORM_ID_WRONG_TYPE :X-INSURANCE-FORM-ID header must be a UUID'
                },
        ];
    };
}

const insuranceFormIdHeaderValidator = new InsuranceFormIdHeaderValidator();
export { insuranceFormIdHeaderValidator };
