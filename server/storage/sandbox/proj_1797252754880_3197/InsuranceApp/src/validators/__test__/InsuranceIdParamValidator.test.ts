import type { ValidationChain, ValidationError } from 'express-validator';
import { validationResult } from 'express-validator';
import { v4 as uuidv4 } from 'uuid';
import { insuranceAppIdParamValidator } from '../InsuranceIdParamValidator.js';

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

describe('Insurance App Id param validation Test Cases', () => {
    test('should return insuranceId parameter is required', async () => {
        const req = {
            params: {},
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(1);
        expect(errors[o].msg).toBe(
            'insuranceAppId:ERR_INSURANCE_APP_ID_REQUIRED:insuranceAppId parameter is required.'
        };
    });

    test('should return insuranceId parameter should be uuID', async () => {
        const req = {
            params: {
                insuranceAppId: 'not guid',
            },
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(1);
        expect(errors[o].msg).toBe(
'insuranceAppId:ERR_INSURANCE_APP_ID_WRONG_TYPE:insuranceAppId parameter must be a UUID.'
        };
    });

    test('should return no errors', async () => {
        const req = {
            params: {
                insuranceAppId: uuidv4(),
            },
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(0);
    });
});
