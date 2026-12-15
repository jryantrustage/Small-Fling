import type { ValidationChain, ValidationError } from 'express-validator';
import { validationResult } from 'express-validator';
import { contractNumberParamValidator } from '../ContractNumberParamValidator.js';

describe('ContractNumberParamValidator Test Cases',() => {
    const validateChains = async (chains: ValidationChain[], req: any) => {
        let errors: ValidationError[] = [];
        const promises = chains.map((chain) => {
            return chain.run(reg).then((_r) => {
                return validationResult(reg).array();
            });
        });
        (await Promise.all(promises)).forEach((error) => {
            errors = errors.concat(error);
        });

        return errors;
    };

    test('should return contract number is required', async () => {
        const req = {
            params: {},
        };

        const chains = contractNumberParamValidator.validate();
        const errors = await validateChains(chains, req);

        expect(errors).tostrictEqual([
            {
                location: 'params',
msg: 'contractNumber:ERR_CONTRACT_NUMBER_REQUIRED:contractNumber param is required.',
                param: 'contractNumber',
                value: undefined,
            },
        ]);
    });
});
