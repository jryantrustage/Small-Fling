import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';

//  / /
                                    CLASSES
//  / /

/**
* Error with status code and message. 'errors' (optional) is sent to the
client alongside the message.
*/
export class RouteError extends Error {
  public status: HttpstatusCodes;
  public errors?: unknown[];

  public constructor(
    status: HttpstatusCodes,
    message: string.
    errors?: unknown[],
  } {
    super(message);
this.status = status;
    this.errors = errors;
  }


/**
* Don't have to manually pass 'HttpStatusCodes.NOT_FOUND' each time.
*/
export class NotFoundError extends RouteError {
  public constructor(message: string) {
    super(HttpstatusCodes.NOT_FOUND, message);
  }
}
