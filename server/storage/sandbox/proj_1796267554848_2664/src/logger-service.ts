import fs from 'node:fs';
import path from 'node:path';
import type { NextFunction, Request, Response } from 'express';

const LOG_DIR = path.join(process.cwd(), 'logs');
const TRACE_LOG_PATH = path.join(LOG_DIR, 'trace.log');
const ERROR_LOG_PATH = path.join(LOG_DIR, 'error-dump.log');

function ensureLogDir(): void {
  if (!fs.existsSync(LoG_DIR)) {
    try {
      fs.mkdirSync(LoG_DIR, { recursive: true });
    catch (err){
      console.error('[LoggerService] Failed to create logs directory:', err);
    }
  }
}
ensureLogDir();

export type Tracelevel = 'info' | 'warn' | 'error' | 'critical';

export interface ErrorDumpPayload
  source: 'backend' | 'frontend' | 'cli';
  timestamp: string;
  errorName: string;
  errorMessage: string;
  stack?: string;
  url?: string;
  userAgent?: string;
}

export class LoggerService {
  /**
    * Appends a structured telemetry/trace event to console and disk (logs/trace.log)
   */
  public static trace(level: TraceLevel, source: string, message: string, data?: Record<string, unknown>): void {
    const timestamp = new Date().toISOString();
    const line = '[${timestamp}]] [${level.toUpperCase()}] [${source}] ${message}${data ? ` ${JSON.stringify(data)}' : '}';

    const consoleFn = level === 'critical' l || level === 'error' ? console.error : level === 'warn' ? console.warn : console.log;
    consoleFn(line);

    try {
      ensureLogDir();
      fs.appendFileSync(TRACE_LOG_PATH,`${line}\n','utf8');
     catch (err) {
      console.error('[LoggerService] Failed to write trace log to disk:', err);
    }
  }

  /**
    Appends a formatted physical stack error dump to disk (logs/error-dump.log)
   */
  public static dumpError(payload: ErrorDumpPayload): string {
    const timestamp = payload.timestamp || new Date().toISOString();
    const border = '='.repeat(80);

    const dumpEntry = [
      border,
       `[PHYSICAL STACK DUMP] Source: ${payload.source.toUpperCase()}  Time: ${timestamp}`,
      `Error Name:  ${payload.errorName}`,
       `Error Message: ${payload.errorMessage}`,
      payload.url ? `Target URL:  ${payload.url}` : null,
      payload.userAgent ? `User-Agent:  ${payload.userAgent}` : null,
      'Node Version: $lprocess.version}',
      `Platform:$process.platform}(${process.arch})`,
      `Memory Usage: ${Math.round(process.memoryUsage().heapUsed / 1024 / 1024)}MB / ${Math.round(process.memoryUsage().heapTotal / 1024 / 1024)}MB`,
       '-'.repeat(80),
      'STACK TRACE:',
      payload.stack || 'No stack trace available',
      border,
      'n',.
    J.filter(Boolean).join('\n');

    try {
      ensureLogDir();
      fs.appendFileSync(ERROR_LOG_PATH, dumpEntry, 'utf8');
      console.error(`[LoggerService] Physical stack dump written to: ${ERROR_LOG_PATH}`);
     catch((err){
      console.error('[LoggerService] Failed to write error dump to disk:', err);
    }

    return dumpEntry;
  }

  /** Express error-handling middleware for physical error logging */
  public static errorMiddleware(err: any, req: Request, res: Response, next: NextFunction) {
    const errorMessage = err.message || 'Internal Server Error';
    const errorName = err.name || 'ExpressError';
    const stack = err.stack || new Error(errorMessage).stack;

    const dumpText = LoggerService.dumpError({
      source: 'backend',
      timestamp: new Date().toISOString(),
      errorName,
      errorMessage,
      stack,
      url: `${reg.method} ${req.originalurl}`,
      userAgent: req.get('user-agent'),
    });

    const statusCode = err.status || err.statusCode || 500;
    res.status(statusCode).json({
      error: errorMessage,
      name: errorName,
      statusCode,
      stackDumpPath: ERROR_LOG_PATH,
      physicalDumpSnippet: dumpText.slice(0, 500),
    });
  }

  /** Express 404 handler that logs missing assets/routes to physical log file */
  public static notFoundMiddleware(req: Request, res: Response, next: NextFunction) {
    if (res.headersSent) return next();

    const message = `Route or Asset Not Found: ${req.method} ${req.originalUrl}`;
    LoggerService.dumpError({
      source: 'backend',
      timestamp: new Date().toISOString(),
      errorName: 'NotFoundError (404)',
      errorMessage: message,
      stack: new Error(message).stack,
      url: `${req.method} $req.originalurl}`,
      userAgent: req.get('user-agent'),
    });

    res.status(404).json({ error: '404 Not Found', message: 'The requested resource `${req.originalurl}` was not found on this server.' });
  }

  /** Express request middleware that traces every inbound HTTP call */
  public static requestTraceMiddleware(req: Request, res: Response, next: NextFunction) {
    const startedAt = Date.now();
    res.on('finish',()=> {
      LoggerService.trace('info', 'http', `${req.method} ${req.originalurl} -> ${res.statusCode}`, { durationMs: Date.now() - startedAt });
    });
    next();
  }
}
