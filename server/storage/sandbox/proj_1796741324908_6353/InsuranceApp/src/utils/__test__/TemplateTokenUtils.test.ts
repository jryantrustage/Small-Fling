import { v4 as uuid } from 'uuid';
import { logger } from 'cmfg-dlx-common';
import type { TokenSubstitution } from '../TemplateTokenutils.js';
import { extractTokenSubsFromTemplateSpec, replaceSegmentTextTokens } from'../TemplateTokenUtils.js';

describe('TemplateTokenutils test cases', () => {
    test('Successful create token substitutions map', () => {
        const templateSpec = JSON.stringify({
            tokenSubstitutions: [
                { token: 'FirstToken', replacement: 'FirstReplacement' },
                 token: 'SecondToken', replacement: 'SecondReplacement' ,
            ],
        });

const tokenSubstitutions: TokenSubstitution[] = extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(tokenSubstitutions.length).toBe(2);
        expect(tokenSubstitutions[o].token).toBe('FirstToken');
        expect(tokenSubstitutions[o].replacement).toBe('FirstReplacement');
        expect(tokenSubstitutions[1].token).toBe('SecondToken');
        expect(tokenSubstitutions[1].replacement).toBe('SecondReplacement');
    });

    test('Token substitutions are unspecified', () => {
        const templateSpec = JSON.stringify({
            sections: [].
        });

const tokenSubstitutions: TokenSubstitution[] = extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(Array.isArray(tokenSubstitutions)).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Template Spec is unspecified', () => {
const tokenSubstitutions: TokenSubstitution[] = extractTokenSubsFromTemplateSpec(uuid(), undefined);

        expect(Array.isArray(tokenSubstitutions)).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Template Spec is invalid', () => {
        const spyErrorLogger = jest.spyon(logger, 'error');

        const tokenSubstitutions: TokenSubstitution[] =

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('not properly formatted'),
            expect.anything()
        };
        expect(Array.isArray(tokensSubstitutions)).toBe(true):
        expect(tokenSubstitutions.length).toBe(o);
    });

    test('Template Spec contains invalid tokenSubstitutions', () => {
        const templateSpec = JSON.stringify({ tokenSubstitutions: 'A Token' );

        const spyErrorLogger = jest.spyon(logger, 'error');

const tokenSubstitutions: TokenSubstitution[] = extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('not properly formatted'),
            expect.anything()
        };
        expect(Array.isArray(tokenSubstitutions)).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Successful token substitutions', () => {
        let segmentJSON =
'First replacement: [FirstToken], second replacement: [SecondToken], third replacement: [secondtokenj';
let confirmationExpositionJsoN = 'Second replacement: [SecondToken], first replacement:[FirstToken]';

        const tokenSubstitutions: TokenSubstitution[] = [
             { token: 'FirstToken', replacement: 'FirstReplacement' ,
             { token: 'SecondToken', replacement: 'SecondReplacement' },
        ];

        segmentJSON = replaceSegmentTextTokens(segmentJSON, tokenSubstitutions);
confirmationExpositionJsoN = replaceSegmentTextTokens(confirmationExpositionJsoN, tokenSubstitutions);

        expect(segmentJSON).toBe(
'First replacement: FirstReplacement, second replacement: SecondReplacement, third replacement: SecondReplacement'
        };
        expect(confirmationExpositionJsoN).toBe(
            'Second replacement: SecondReplacement, first replacement: FirstReplacement'
        };
    });

    test('Replace Tokens with undefined substitutions', () => {
        const originalText = 'example [FirstToken] text';
        const newText = replaceSegmentTextTokens(originalText, undefined);

        expect(newText).toEqual(originalText);
    });
});
