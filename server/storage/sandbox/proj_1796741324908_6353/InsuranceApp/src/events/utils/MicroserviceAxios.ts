/* eslint-disable class-methods-use-this */
import type { AxiosRequestConfig } from 'axios';
import axios from 'axios';
import { logger } from 'cmfg-dlx-common';

class MicroserviceAxios {
    private buildoptions = (headers: Record<string, string>): AxiosRequestConfig => {
        return {
            headers,
            responseType: 'json',
            timeout: 5000,
        };
    };

    public get = async <T>(url: string, headers: Record<string, string>): Promise<T> => {
        const data = axios
            .get<T>(url, this.buildoptions(headers))
            .then((res) => {
logger.debug(`Received ${res.status} status and data${JSON.stringify(res.data)}`);
                return res.data as T;
            }]
            .catch((err) => {
logger.error(`Error when hitting ${url} with$(JSON.stringify(err.response.data)}`);
throw Error(`${err.code} error interacting with integration layer: ${err.message} ${err.stack}`);
            });
        return data;
    };

// public post = async <T, B>(url: string, headers: Record<string, string>, body?: B Iundefined): Promise<T> => {
         const data = axios
           .post<T>(url, body, this.buildoptions(headers))
           .then((res) => {
             logger.debug(`Received ${res.status} status and data ${JSON.stringify(res.data)}`);
             return res.data as T;

           .catch((err) => {
// logger.error(`Error when hitting ${url} with$(JSON.stringify(err.response.data)}`);
//  throw Error(`${err.code} error interacting with integration layer: ${err.message}${err.stack}`);
    /);
         return data;


// public put = async <T, B>(url: string, headers: Record<string, string>, body?: B l undefined): Promise<T> => {
         const data = axios
           .put<T>(url, body, this.buildoptions(headers))
           .then((res) => {
             logger.debug(`Received ${res.status} status and data ${JSON.stringify(res.data)}`);
             return res.data as T;

           .catch((err) => {
// logger.error(`Error when hitting ${url} with${JSON.stringify(err.response.data)}`);
//  throw Error(`${err.code} error interacting with integration layer: ${err.message}${err.stack}`);
    /);
         return data;


       public delete = async <T>(url: string, headers: Record<string, string>): Promise<T> => {
         const data = axios
           .delete<T>(url, this.buildoptions(headers))
           .then((res) => {
             logger.debug(`Received ${res.status} status and data ${JSON.stringify(res.data)}`);
             return res.data as T;

           .catch((err) => {
// logger.error(`Error when hitting ${url} with${JSON.stringify(err.response.data)}`);
//  throw Error(`${err.code} error interacting with integration layer: ${err.message}${err.stack}`);
    /);
         return data;

}

export const microserviceAxios = new MicroserviceAxios();
