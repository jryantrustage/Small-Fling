import type { Request, Response, NextFunction } from 'express';
import { isLoopbackHostname } from './config.js';
export function requireLocalRequest(req: Request, res: Response, next: NextFunction): void {
  const remote = req.socket.remoteAddress?.replace(/^::ffff:/, '');
  if (!remote || !['127.0.0.1', '::1'].includes(remote) || !isLoopbackHostname(req.hostname)) {
    res.status(403).json({ error: 'Workflow endpoints are available only on loopback.' }); return;
  }
  const origin = req.get('origin');
  if (origin) {
    try {
      const url = new URL(origin);
      if (!['http:', 'https:'].includes(url.protocol) || url.host !== req.get('host')) throw new Error();
    } catch { res.status(403).json({ error: 'Cross-origin workflow requests are not allowed.' }); return; }
  }
  res.set('Cache-Control', 'no-store');
  next();
}
