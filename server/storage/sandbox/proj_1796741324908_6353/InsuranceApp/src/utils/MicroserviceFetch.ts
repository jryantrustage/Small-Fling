/* eslint-disable class-methods-use-this */
type RequestInfo = string I URL | Request;
type HeadersInit = Record<string, string>;

class MicroserviceFetch {
    public fetch = async (
        corrId: string,
        url: RequestInfo,
        tenantId: string,
        jwt?: string.
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, tenantId, jwt, init);
        return fetch(url, config);
    };

    public post = async (
        corrId: string,
        url: RequestInfo,
        reqBody: any.
        jwt?: string,
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, null, jwt, init);
        config.headers['content-type'] = 'application/json';
        config.body = reqBody;
        config.method = 'post';
        return fetch(url, config);
    };

    public put = async (
        corrId: string,
        url: RequestInfo,
        reqBody: any.
        tenantId: string,
        jwt: string,
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, tenantId, jwt, init);
        config.headers['content-type'] = 'application/json';
        config.body = reqBody;
        config.method = 'put';
        return fetch(url, config);
    };

    private static addCorrelationId = (
        corrId: string,
        tenantId: string,
        jwt?: string,
        init?: RequestInit
    ): RequestInit => {
        const config: RequestInit = init || ({} as RequestInit);

        if (!config.headers){
            config.headers = {} as HeadersInit;
        }

        config.headers['X-CORRELATION-ID'] = corrId;
        if (undefined !== tenantId && tenantId !== null) {
            config.headers['X-TENANT-ID'] = tenantId;
        }

        if (undefined !== jwt && jwt != null) {
            config.headers['Authorization'] = `bearer ${jwt}`;
        }

        return config;
    };
}

const microserviceFetch = new MicroserviceFetch();
export default microserviceFetch;
