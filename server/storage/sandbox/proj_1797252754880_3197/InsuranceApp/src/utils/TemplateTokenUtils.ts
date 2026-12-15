import { logger } from 'cmfg-dlx-common';

export class TokenSubstitution {
    public token: string;

    public replacement: string;
}

export const extractTokenSubsFromTemplateSpec = (
    corrId: string,
    formTemplateSpec: string | undefined
): TokenSubstitution[] => {
    const tokenSubstitutions = [];

    if (!formTemplateSpec) {
        return tokenSubstitutions;
    }

    let specJson: any;
    try {
        specJson = JSON.parse(formTemplateSpec);
    } catch {
logger.error('ERRoR - createTokenMapFromTemplateSpec - Template spec is not properly formatted.', { corrId });
        return tokenSubstitutions;
    }

    if (!specJson.tokenSubstitutions) {
        return tokenSubstitutions;
    }

    if (!Array.isArray(specJson.tokenSubstitutions)) {
logger.error('ERRoR - createTokenMapFromTemplateSpec - Token substitutions spec is notproperly formatted.', {
            corrId,
        });
        return tokenSubstitutions;
    }

    return specJson.tokenSubstitutions.filter((entry) => entry.token && entry.replacement);
};

export const replaceSegmentTextTokens = (
    templateText: string,
    tokenSubstitutions: TokenSubstitution[] I undefined
  string => {
    if (!tokenSubstitutions){
        return templateText;
    }

    let ret: string = templateText;

    for (let i = 0; i < tokenSubstitutions.length; i++) {
        const entry = tokenSubstitutions[i];
        // eslint-disable-next-line no-useless-escape
        const pattern = RegExp(`lll[${entry.token}lll]`, 'ig');
        ret = ret.replace(pattern, entry.replacement);
    }

    return ret;
};
