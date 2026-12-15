[[
// Controller for the /info support service endPoint.
[[
[[

import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { responseBuilder } from 'cmfg-dlx-common';
import ipaddr from 'ipaddr.js';

import moment from 'moment';
import pkgJson from '../utils/PackageInfo.js';

class InfoController {
    private readonly servicestartup = moment.utc(); // timestamp captured at startup (uTc)

public getInfo = async (req: MicroserviceRequest, res: MicroserviceResponse): Promise<MicroserviceResponse> => {
        let xff;
        let xfp;
        let xfh: any  undefined;

        if (typeof req?.headers === 'string') {
            xff = undefined;
            xfp = undefined;
            xfh = undefined;
        else {
            xff = req?.get('x-forwarded-for');
            xfp = req?.get('x-forwarded-proto');
            xfh = req?.get('x-forwarded-host');
        }
        let cleanIp: string | undefined;
        if (req?.ip !== undefined) {
            const addr = ipaddr.process(req?.ip);
            cleanIp = addr.toString();
            if (addr.kind() === 'ipv6'){
                if ((addr as ipaddr.IPv6).isIPv4MappedAddress()) {
                    cleanIp = (addr as ipaddr.IPv6).toIPv4Address().toString();
                }
                if (addr.range()=== 'loopback'){
                    cleanIp = '127.0.0.1'; // we're testing with localhost
                }
            }
        }

        const payload = {
            name: pkgJson.name,
            version: pkgJson.version,
            apiVersion: pkgJson.apiVersion,
            startTimestamp: this.servicestartup,
allowPublicStartApp: process.env.ALLOW_PUBLIC_START_APPLICATION ?? 'ERROR - Not Defined',
            Vault: process.env.KEY_VAULT_NAME ?? 'ERROR - Not Defined',
            database: '$(process.env.DB_SERvER ?? 'Server Not Defined'} - $process.env.DB_NAME'
encryptionService:`${process.env.DLX_ENCRYPTION_API_HOST}${process.env.DLX_ENCRYPTION_API_BASE_PATH}`,
tenantManagementService:`${process.env.DLX_TENANT_API_HOST}${process.env.DLX_TENANT_API_BASE_PATH}`,
productManagementService:`${process.env.DLX_PRODUCT_MGMT_API_HOST}${process.env.DLX_PRODUCT_MGMT_API_BASE_PATH}`,
insuranceProviderAdapterService:`${process.env.IPA_API_HOST}${process.env.IPA_API_BASE_PATH}`,
            redirectUrlBase: process.env.REDIRECT_URL_BASE ?? 'ERROR - Not Defined',
            redirectUrlMaxUses: process.env.REDIRECT_URL_MAX_USES ?? 'Not Defined (default 1)',
redirectUrlExpirationSeconds: process.env.REDIRECT_URL_EXP_SECS ?? 'Not Defined(default 60)',
inactivityTimeoutSeconds: process.env.INACTIVITY_TIMEOUT_SECS ?? 'Not Defined(default 600)',
            remoteIP: req?.connection?.remoteAddress,
            host: req?.hostname,
            path: req?.path,
            xforwardedfor: xff ?? 'Not Defined',
            xforwardedproto: xfp ?? 'Not Defined',
            xforwardedhost: xfh ?? 'Not Defined',
            calculatedIP: cleanIp ?? 'Not Defined',
        };
        return responseBuilder.Ok(res, payload);
    };
}

export const infoController = new InfoController();
