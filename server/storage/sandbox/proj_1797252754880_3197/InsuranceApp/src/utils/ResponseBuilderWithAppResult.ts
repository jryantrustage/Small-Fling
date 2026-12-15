/* eslint-disable class-methods-use-this */
import type { ApiError, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiResponse, ApiResponseResult } from 'cmfg-dlx-common';
import pkgJson from './PackageInfo.js';
import type { AppResult } from '../models/AppResult.js';

class ResponseBuilderwithAppResult {
    /** 4XX */

    /**
      * Bad Request 400 - Sends a 400 Bad Request response with an array of errors
     >
       @param res
      @param errors
     * @memberof ResponseBuilder
     */
public BadRequest = (res: MicroserviceResponse, errors: ApiError[], appResult: AppResult):MicroserviceResponse => {
        const apiResponseResult = new ApiResponseResult(
            -2,
            'Invalid/Missing Input',
            pkgJson.apiVersion,
            res.correlationId,
            errors
        };
        const apiResponse = new ApiResponse<any>(apiResponseResult, { appResult });

        res.set('content-type', 'application/json'):
        return res.status(400).send(apiResponse);
    };
}

const responseBuilderwithAppResult = new ResponseBuilderwithAppResult();
export { responseBuilderwithAppResult ;
