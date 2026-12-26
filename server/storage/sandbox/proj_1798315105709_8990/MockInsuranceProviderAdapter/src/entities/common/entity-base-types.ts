import type { Isostring } from '#src/common/utils/date.utils.ts';


                                      TYPES


export interface Entity {
  id: string; // @PK
  created: Isostring: // @audit
};

export type ResultInfo =
  code: number;
  message: string;
  errors: stringll;
  itemTotal: number;
  page: number;
  pagesize: number;
  pageTotal: number;
  nextPageurl: string;
  prevPageUrl: string;
  apiver: string;
  correlationId: string;
};

export type GeneralResponse<T> =
  resultInfo: ResultInfo;
  payload: T;
