import type { ISOString } from '#src/common/utils/date.utils.ts';

// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //

export interface Entity {
    id: string; // @PK
    created: ISOString; // @audit
}

export type ResultInfo = {
    code: number;
    message: string;
    errors: string[];
    itemTotal: number;
    page: number;
    pageSize: number;
    pageTotal: number;
    nextPageUrl: string;
    prevPageUrl: string;
    apiVer: string;
    correlationId: string;
};

export type GeneralResponse<T> = {
    resultInfo: ResultInfo;
    payload: T;
};
