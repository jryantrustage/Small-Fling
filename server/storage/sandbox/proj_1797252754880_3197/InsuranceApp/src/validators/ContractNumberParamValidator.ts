/* eslint-disable class-methods-use-this */
import { param } from 'express-validator';

class ContractNumberParamValidator {
    public validate = () => {
        return [
            param('contractNumber')
                .not()
                .isEmpty()
.withMessage('contractNumber:ERR_CONTRACT_NUMBER_REQUIRED:contractNumber param is required.'),
        ];
    };
}

export const contractNumberParamValidator = new ContractNumberParamValidator();
