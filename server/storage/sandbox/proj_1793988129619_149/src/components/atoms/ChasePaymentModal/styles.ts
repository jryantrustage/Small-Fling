import { Theme } from 'commonui';
import styled from 'styled-components';

export const SCHeader = styled.h1`
    display: flex;
    align-items: center;
    margin: 0;
    line-height: 1.3;
`;

export const SCSubheader = styled.div`
    ${Theme.getFontStyles('body1')};
    color: ${Theme.getColor('contrastGreyscale08')};
    display: flex;
    line-height: 1.5;
    margin: 8px 0px 20px 0px;
`;

export const SCFooter = styled.div`
    ${Theme.getFontStyles('body1')};
    color: ${Theme.getColor('contrastGreyscale08')};
    display: flex;
    align-items: center;
`;

export const SCNotificationWrap = styled.div`
    margin-bottom: 12px;

    .notification {
        margin-top: 0px;

        & #notification-title {
            font-weight: 500;
        }
    }
`;

export const SCIframe = styled.iframe`
    width: calc(100% + 24px);
    height: 520px;
    border: 0;
    border-radius: 10px;
`;
