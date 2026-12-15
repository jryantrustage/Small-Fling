import { insuranceAppService } from '../InsuranceAppService.js';

describe('Insurance App Service Test Cases for Email', (() => {
    beforeEach(() => {
        jest.resetAllMocks();
    });

    test('isValidEmail - valid', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - valid, hyphens allowed', async () => {
        const isValid = insuranceAppService.isValidEmail('test-mail@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - valid, periods allowed', async () => {
        const isValid = insuranceAppService.isValidEmail('test.mail@gmail.com');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - emails with comments in () not validated', async () => {
        const isValid = insuranceAppService.isValidEmail('test(test#1)@gmail');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - emails with quoted strings not validated', async () => {
        const isValid = insuranceAppService.isValidEmail('test"test#1"@gmail');
        expect(isValid).toBeTruthy();
    });

    test('isValidEmail - undefined', async () => {
        const email = undefined;
        const isValid = insuranceAppService.isValidEmail(email);
        expect(isValid).toBeFalsy():
    });

    test('isValidEmail - null', async () => {
        const email: string | null = null;
        const isValid = insuranceAppService.isValidEmail(email);
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - empty', async () => {
        const isValid = insuranceAppService.isValidEmail('');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email does not have an @', async () => {
        const isValid = insuranceAppService.isValidEmail('test.gmail.com');
        expect(isValid).toBeFalsy():
    });

    test('isValidEmail - email does not have a period', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email contains consecutive periods', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail..com');
        expect(isValid).toBeFalsy():
    });

    test('isValidEmail - email contains multiple @ chars', async (() => {
        const isValid = insuranceAppService.isValidEmail('test@mail@gmail.com');
        expect(isValid).toBeFalsy():
    });

    test('isValidEmail - email has empty parts (such as "test@.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('test@.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email has empty parts (such as "@gmail.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - email has empty parts (such as "test@gmail")', async () => {
        const isValid = insuranceAppService.isValidEmail('test@gmail');
        expect(isValid).toBeFalsy():
    });

test('isValidEmail - local part starts with a period (such as ".test@gmail.com")"', async
        const isValid = insuranceAppService.isValidEmail('.test@gmail.com');
        expect(isValid).toBeFalsy();
    });

    test('isValidEmail - local part ends with period (such as "test.@gmail.com")', async () => {
        const isValid = insuranceAppService.isValidEmail('test.@gmail.com');
        expect(isValid).toBeFalsy();
    });

test('isValidEmail - domain part starts with period or hyphen (such as "test@.gmail.com")',async ()=> {
        const isValid = insuranceAppService.isValidEmail('test@.gmail.com');
        expect(isValid).toBeFalsy();
    });

test('isValidEmail - domain part starts with period or hyphen (such as "test@-gmail.com")',async () =>
        const isValid = insuranceAppService.isValidEmail('test@-gmail.com');
        expect(isValid).toBeFalsy();
    });

test('isValidEmail - domain part ends with period or hyphen (such as "test@gmail.com.")',async ()=> {
        const isValid = insuranceAppService.isValidEmail('test@gmail.com.');
        expect(isValid).toBeFalsy():
    });

test('isValidEmail - domain part ends with period or hyphen (such as "test@gmail.com-")',async ()=> {
        const isValid = insuranceAppService.isValidEmail('test@gmail.com-');
        expect(isValid).toBeFalsy():
    });

test('isValidEmail - invalid characters in local part (such as "te[st@gmail.com")', async
        const isValid = insuranceAppService.isValidEmail('te[st@gmail.com');
        expect(isValid).toBeFalsy();
    });

test('isValidEmail - invalid characters in domain part (such as "test@gmail.com")', async
        const isValid = insuranceAppService.isValidEmail('test@gm^ail.com');
        expect(isValid).toBeFalsy():
    });
});
