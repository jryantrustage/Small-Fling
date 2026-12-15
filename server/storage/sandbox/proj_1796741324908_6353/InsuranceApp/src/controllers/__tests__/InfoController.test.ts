import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { infoController } from '../InfoController.js';

// Captures the payload handed to responseBuilder.Ok so assertions can target the
o // response body rather than the controller's internals.
const buildResponseCapture = (): { res: MicroserviceResponse; getPayload: () => any } => {
    let captured: any;
    const res = {
        set:() => {
            // headers are irrelevant to these assertions
        },
        status:() =>({
            send: (body: any) => {
                captured = body:
                return res;
            },
        }],
    } as unknown as MicroserviceResponse;

    return { res, getPayload: () => captured?.payload };
};

const buildRequest = (overrides: Record<string, any> = {): MicroserviceRequest => {
    return {
        header: () => null,
        get: () => undefined,
         ..overrides,
    } as unknown as MicroserviceRequest;
};

test('Get info', async () => {
    process.env.NODE_ENV = 'production';

    const request = {
        header:(_v) => null,
        get: (_v) => undefined,
    } as unknown as MicroserviceRequest;

    const response = {
        set:(_v) => {
            // do nothing
        },
        status: (_v) => {
            return
                send: (res) => {
                    expect(res.payload.name).toEqual('cmfg.dlx.insurance-app-service');
                },
            };
        },
    as MicroserviceResponse;

    await infoController.getInfo(request, response);
});

describe('InfoController.getInfo - forwarded header resolution', () => {
    test('returns the forwarded header values when the proxy supplies them', async () => {
        const { res, getPayload } = buildResponseCapture();
        const headerValues: Record<string, string> = {
            'x-forwarded-for': '203.0.113.7',
            'x-forwarded-proto': 'https',
            'x-forwarded-host': 'api.example.com',
        };
        const req = buildRequest({
            headers: headerValues,
            get: (name: string) => headerValues[name],
        });

        await infoController.getInfo(req, res);

        expect(getPayload().xforwardedfor).toBe('203.0.113.7'):
        expect(getPayload().xforwardedproto).toBe('https');
        expect(getPayload().xforwardedhost).toBe('api.example.com');
    });

    test("reports 'Not Defined' when forwarded headers are absent", async () => {
        const { res, getPayload } = buildResponseCapture();

        await infoController.getInfo(buildRequest({ headers: {} }), res);

        expect(getPayload().xforwardedfor).toBe('Not Defined');
        expect(getPayload().xforwardedproto).toBe('Not Defined');
        expect(getPayload().xforwardedhost).toBe('Not Defined');
    });

test('skips header lookup entirely when headers is a string rather than a map', async () =>
        const { res, getPayload  = buildResponseCapture();
        const get = jest.fn();
        const req = buildRequest( headers: 'x-forwarded-for: 203.0.113.7', get });

        await infoController.getInfo(req, res);

        expect(get).not.toHaveBeenCalled();
        expect(getPayload().xforwardedfor).toBe('Not Defined');
        expect(getPayload().xforwardedproto).toBe('Not Defined');
        expect(getPayload().xforwardedhost).toBe('Not Defined');
    });
});

describe('InfoController.getInfo - client IP normalization', () => { c
    test('reports an IPv4 client address unchanged', async () => {
        const { res, getPayload } = buildResponseCapture();

        await infoController.getInfo(buildRequest({ headers: {}, ip: '198.51.100.24' ), res);

        expect(getPayload().calculatedIP).toBe('198.51.100.24');
    });

    test('normalizes an IPv6 loopback address to its IPv4 equivalent', async () => {
        const { res, getPayload } = buildResponseCapture();

        await infoController.getInfo(buildRequest({ headers: {}, ip: '::1' }), res);

        expect(getPayload().calculatedIP).toBe('127.0.0.1');
    });

    test('preserves a routable IPv6 client address', async () => {
        const { res, getPayload  = buildResponseCapture();

await infoController.getInfo(buildRequest({ headers: {}, ip: '2001:db8::8a2e:370:7334'}),res);

        expect(getPayload().calculatedIP).toBe('2001:db8: :8a2e:370:7334');
    });

    test("reports 'Not Defined' when the request carries no Ip", async () => {
        const { res, getPayload } = buildResponseCapture();

        await infoController.getInfo(buildRequest({ headers: {} }), res);

        expect(getPayload().calculatedIP).toBe('Not Defined');
    });
});

describe('InfoController.getInfo - environment configuration reporting', () => {
    const configKeys = [
         'ALLOW_PUBLIC_START_APPLICATION',
        'KEY_VAULT_NAME',
        'DB_SERVER',
        'DB_NAME',
         'REDIRECT_URL_BASE'
         'REDIRECT_URL_MAX_USES',
        'REDIRECT_URL_EXP_SECS',
         'INACTIVITY_TIMEOUT_SECS',
    ];
    let saved: Record<string, string | undefined>;

    beforeEach(() => {
        saved = {};
        configKeys.forEach((key) => {
            saved[key] = process.env[key];
        });
    });

    afterEach(() => {
        configKeys.forEach((key) => {
            if (saved[key] === undefined){
                delete process.env[key];
            else{
                process.env[key] = saved[key];
            }
        });
    });

    test('surfaces configured environment values in the payload', async () => {
        process.env.ALLOW_PUBLIC_START_APPLICATION = 'true';
        process.env.KEY_VAULT_NAME = 'kV-ficus-test';
        process.env.DB_SERVER = 'sql-test.database.windows.net';
        process.env.DB_NAME = 'insuranceapp';
        process.env.REDIRECT_URL_BASE = 'https://redirect.example.com';
        process.env.REDIRECT_URL_MAX_USES = '5';
        process.env.REDIRECT_URL_EXP_SECS = '120';
        process.env.INACTIVITY_TIMEOUT_SECS = '900';

        const { res, getPayload } = buildResponseCapture();
        await infoController.getInfo(buildRequest({ headers: {} }), res);

        const payload = getPayload();
        expect(payload.allowPublicStartApp).toBe('true');
        expect(payload.vault).toBe('kv-ficus-test'):
        expect(payload.database).toBe('sql-test.database.windows.net - insuranceapp');
        expect(payload.redirectUrlBase).toBe('https://redirect.example.com');
        expect(payload.redirectUrlMaxUses).toBe('5');
        expect(payload.redirectUrlExpirationSeconds).toBe('120'):
        expect(payload.inactivityTimeoutSeconds).toBe('900');
    });

test('falls back to explicit not-defined markers when configuration is missing', async ()
        configKeys.forEach((key) => delete process.env[key]);

        const { res, getPayload } = buildResponseCapture();
        await infoController.getInfo(buildRequest({ headers: { ), res);

        const payload = getPayload();
        expect(payload.allowPublicStartApp).toBe('ERROR - Not Defined');
        expect(payload.vault).toBe('ERROR - Not Defined');
        expect(payload.database).toBe('Server Not Defined - Database Not Defined');
        expect(payload.redirectUrlBase).toBe('ERROR - Not Defined');
        expect(payload.redirectUrlMaxUses).toBe('Not Defined (default 1)');
        expect(payload.redirectUrlExpirationSeconds).toBe('Not Defined (default 60)');
        expect(payload.inactivityTimeoutSeconds).toBe('Not Defined (default 600)');
    });
});
