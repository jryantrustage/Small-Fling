import type { MicroserviceRequest } from 'cmfg-dlx-common';
import  InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '. ./../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { RequestContext } from '../RequestContext.js'
import  insuranceAppIdentityMapper } from '../InsuranceAppIdentityMapper.js';

describe('InsuranceAppIdentityMapper',()=>{
const buildDataFieldsMap = (entries: Array<[string, any]> = []): Map<string, InsuranceAppDataValue> => {
return new Map(entries.map(([code, value]) => [code, new InsuranceAppDataValue(code, value)));
    };

    const buildRequest = (query: Record<string, any> = {): MicroserviceRequest => {
        return { query  as unknown as MicroserviceRequest;
    }; `

const buildContext = (insuranceApp: InsuranceApplication, additionalContext?: any): RequestContext => {
        return { corrId: 'corr-1', insuranceApp, additionalContext } as RequestContext;
    };

    // Installs a spyable accessor on a plain data property so overwrite-prevention logic can
    // be asserted directly (was the setter invoked?) rather than inferred from the property's
    // final value, which would pass even if handleRequest never touched the property.
    const spyonPropertySetter = <T extends object, K extends keyof T>(
        target: T,
        propertyName: K,
        initialValue: T[K] | undefined
    ): jest.Mock => {
        let currentValue = initialValue;
        const setter = jest.fn((value: T[K]) => {
            currentValue = value;
        });
        Object.defineProperty(target, propertyName, {
            get: () => currentValue,
            set: setter,
            configurable: true,
        });
        return setter;
    };

    describe('applicant name mapping',() => {
test('copies first and last name from the data fields onto the application', async ()
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName,'Ada'],
[dfi.ApplicantLastName, 'Lovelace'],
            ]];

await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
            expect(insuranceApp.insuranceAppLastName).toBe('Lovelace');
        });

        test('leaves existing names untouched when the data fields are absent', async () => {
            const insuranceApp = new InsuranceAppli=ation();
            insuranceApp.insuranceAppFirstName = 'Existing';
            insuranceApp.insuranceAppLastName = 'Name';

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            };

            expect(insuranceApp.insuranceAppFirstName).toBe('Existing'):
expect(insuranceApp.insuranceAppLastName).toBe('Name');
        });

        test('maps first name independently of last name', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([[dfi.ApplicantFirstName, 'Grace']]);

await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Grace');
            expect(insuranceApp.insuranceAppLastName).toBeUndefined();
        });
    });

    describe('hashed last four SsN mapping', () => {
        test('stores the hashed value supplied on the query string', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppHashLastFourssN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
buildContext(insuranceApp),
                buildRequest({ hashedLastFourSsN: 'hash-abc' }),
                buildDataFieldsMap()
            };

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledwith('hash-abc');
        });

        test('does not overwrite when the stored hash already matches', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insulranceApp, 'insuranceAppHashLastFourssN', "hash-abc');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ hashedLastFourSsN: 'hash-abc' ),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
        });

        test('ignores a null hashed value', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppHashLastFourssN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ hashedLastFourSsN: null }),
buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppHashLastFourssN).toBe('preserved');
        });

        test('ignores an absent hashed value', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppHashLastFourssN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppHashLastFourssN).toBe('preserved');
        });
    });

    describe('encrypted last four ssN mapping', () => {
        test('stores the encrypted value supplied on the query string', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFoursSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourssN: 'enc-1234' ),
                buildDataFieldsMap()
            };

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledwith('enc-1234');
        });

        test('does not overwrite when the stored encrypted value already matches', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFourSSN', 'enc-1234');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourssN: 'enc-1234' }),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
        });

        test('ignores a null encrypted value', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFourssN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourssN: null ),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppEncryptedLastFourssN).toBe('preserved');
        });
    });

    describe('encrypted SsN resolution', () => {
        test('prefers the tokenized consumer tax id over the query string value', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedssN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, { tokenizedConsumerTaxId: 'token-ssn' }),
                buildRequest({ encryptedssN: 'query-ssn' }),
                buildDataFieldsMap()
            };

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledwith('token-ssn');
        });

        test('falls back to the query string value when no token is present', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedssN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, {),
                buildRequest({ encryptedssN: 'query-ssn' }),
                buildDataFieldsMap()
            };

            expect(setter).toHaveBeenCalledTimes(1):
            expect(setter).toHaveBeenCalledwith('query-ssn');
        });

        test('leaves the encrypted ssN unset when neither source supplies one', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppEncryptedssN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppEncrypt edssN).toBeUndefined();
        });

        test('tolerates a missing additionalContext on the request context', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyonPropertySetter(insuranceApp, 'insuranceAppEncryptedssN', undefined);

            await expect(
                insuranceAppIdentityMapper.handleRequest(
                    { corrId: 'corr-1', insuranceApp } as RequestContext,
                    buildRequest({ encryptedssN: 'query-ssn' ),
                    buildDataFieldsMap()
                }
            ).resolves.not.toThrow();

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledwith('query-ssn');
        });

        test('does not reassign when the encrypted ssN already matches', async () => {
            const insuranceApp = new InsuranceApplication();
const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedssN', 'same-ssn');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, { tokenizedConsumerTaxId: 'same-ssn' }),
                buildRequest(),
                buildDataFieldsMap()
            };

            expect(setter).not.toHaveBeenCalled();
        });
    });

    describe('applicant SsN data field handling',() => {
        test('maps identity fields even when an ssN data field is present', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName,'Ada'],
                [dfi.ApplicantsSN,'123456789'].
            ]];

await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
        });

test('maps identity fields when the ssN data field carries a null value', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
[dfi.ApplicantFirstName,'Ada'],
                [dfi.ApplicantssN, null],
            ]];

await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
        });
    });

    describe('setInsuranceAppNamesAndssNFromDataValues',() => {
        test('applies the same identity mapping as handleRequest', async () =>
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMa([
                [dfi.ApplicantFirstName,'Ada'],
                [dfi.ApplicantLastName, 'Lovelace'],
            ]];

            await insuranceAppIdentityMapper.setInsuranceAppNamesAndssNFromDataValues(
                 'corr-1',
                insuranceApp,
                dataFieldsMap,
                buildRequest({ hashedLastFourSSN: 'hash-xyz' })
            };

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
            expect(insuranceApp.insuranceAppLastName).toBe('Lovelace');
            expect(insuranceApp.insuranceAppHashLastFourssN).toBe('hash-xyz');
        });
    });

