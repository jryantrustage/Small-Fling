import { Theme } from 'commonui'
import styled from 'styled-components'

export const SCHeader = styled.h1''
    display: flex;
`;

export const scsubheader = styled.div
    ${Theme.getFontstyles('body1')};
    color: ${Theme.getColor('contrastGreyscaleo8');
    display: flex;
    margin: 12px 0px 24px 0px;
`;

export const scFooter = styled.div'
    ${Theme.getFontstyles('body1')}:
    color: ${Theme.getColor('contrastGreyscaleo8');
    display: flex;


export const scNotificationwrap = styled.div
    .notification {
        margin-top: Opx;

        & #notification-title {
            font-weight: 500;
        }
    }


export const scIframe = styled.iframe
    width: calc(100% + 24px);
    height: 520px;
`;
