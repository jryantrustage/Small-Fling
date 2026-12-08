import { Theme } from 'commonui';
import { MoneyIncrement } from 'components/molecules/MoneyIncrement';
import styled from 'styled-components';

export const SCHeader = styled.h2`
    ${Theme.getFontStyles('title3')}
    color: ${Theme.getColor('contrastBlack')};
    margin: 0 0 16px 0;
    line-height: 1.3;

    ${Theme.getMediaQuery(Theme.SM)} {
        ${Theme.getFontStyles('title4')}
    }
`;

export const SCDisclaimer = styled.div`
    color: ${Theme.getColor('contrastGreyscale08')};
    ${Theme.getFontStyles('body2')}
    line-height: 1.5;
    margin-bottom: 28px;
`;

export const SCProductLabel = styled.div`
    ${Theme.getFontStyles('body2')}
    font-weight: 500;
    color: ${Theme.getColor('contrastBlack')};
    margin-bottom: 4px;
`;

export const SCSummaryLabel = styled.div`
    ${Theme.getFontStyles('body2')}
    color: ${Theme.getColor('contrastGreyscale08')};
`;

export const SCMoneyIncrement = styled(MoneyIncrement)`
    margin: 12px 0 8px;
`;

export const SCCoverageValue = styled.div`
    ${Theme.getFontStyles('title4')}
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: ${Theme.getColor('contrastBlack')};
    margin: 4px 0 20px 0;
`;

export const SCCoverageLimitLabel = styled.div`
    ${Theme.getFontStyles('body2')}
    color: ${Theme.getColor('contrastGreyscale08')};
    margin-bottom: 10px;
`;
