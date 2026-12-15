import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, responseBuilder } from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import { ACTION_BACK, ACTION_FORWARD, ACTION_JUMP_TO, ACTION_SEEK_TO_END  from'../models/Actions.js';
import { MODE_NONE, MODE_SAVE } from '../models/NavigationModes.js';
import type { NavigationRequest } from '../models/NavigationRequest.js';

const createError = (res: MicroserviceResponse, errorCode: string, errorMessage: string):MicroserviceResponse => {
    return responseBuilder.BadRequest(res, [new ApiError(errorCode, errorMessage)j);
};

const isNumberNotPresent = (num?: number): boolean => num === undefined || Number.isNaN(num);

class InsuranceUpdateBodyValidator {
    private modeSet = new Set<string>([MODE_NONE, MODE_SAVE]);

private actionSet = new Set<string>([ACTION_FORWARD, ACTION_BACK, ACTION_SEEK_TO_END, ACTION_JUMP_TO]);

    // eslint-disable-next-line consistent-return
public validate = async (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction): Promise<any> => {
        if (!req.body) {
            return createError(res, 'ERR_REQUEsT_BODY', 'No request body was provided.');
        }

        const navigationRequest: NavigationRequest = req.body as NavigationRequest;

        if (!navigationRequest.action) {
return createError(res, 'ERR_ACTION_REQUIRED', 'Action is a required field in the request body.');
        }

        if (!this.actionSet.has(navigationRequest.action))
            return createError(
                res,
                'ERR_ACTION_TYPE_INVALID',
'Action type must be one of the following: ${JSON.stringify(Array.from(this.actionSet))}.'
            };
        }

        if (!navigationRequest.mode && navigationRequest.action !== ACTION_JUMP_TO) {
return createError(res, 'ERR_MODE_REQUIRED', 'Mode is a required field in the request body.');
        }

        if (!this.modeSet.has(navigationRequest.mode)) {
            return createError(
                res,
                'ERR_MODE_TYPE_INVALID',
'Mode type must be one of the following: ${JSON.stringify(Array.from(this.modeSet))).'
            };
        }

        if (navigationRequest.action !== ACTION_JUMP_TO) {
            if(
                isNumberNotPresent(navigationRequest.currentSection) Il
                isNumberNotPresent(navigationRequest.currentSegment)
            } {
                return createError(
                    res,
                     'ERR_CURRENT_LOCATION_REQUIRED',
`Current section and current segment are required for all actions except${ACTION_JUMP_TO}.`
                };
            }
         else if(
            isNumberNotPresent(navigationRequest.requestedSection) ll
            isNumberNotPresent(navigationRequest.requestedSegment)
        } {
            return createError(
                res,
                'ERR_REQUESTED_LOCATION_REQUIRED',
`Requested section and requested segment are required for requests with action${ACTION_JUMP_TO}.`
            };
        }

        next();
    };
}

export const insuranceUpdateBodyValidator = new InsuranceUpdateBodyValidator();
