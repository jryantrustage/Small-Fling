import styled, { css } from 'styled-components';
import { Theme } from 'commonui';

export const SCCardTag = styled.div`
    position: absolute;
    top: 0;
    left: 0;
    overflow: hidden;
    height: 24px;
    width: 240px;
    border-top-left-radius: 20px;
    pointer-events: none;
`;

export const SCTag = styled.div<{ displayed: boolean; bgColor?: string; fontColor?: string }>`
    position: absolute;
    ${Theme.getFontStyles('label4')}
    padding: 0 18px;
    height: 24px;
    line-height: 24px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    white-space: nowrap;
    color: ${Theme.getColor('contrastWhite')};
    border-bottom-right-radius: 20px;
    transition-property: left, visibility;
    transition-duration: 0.25s, 0s;
    transition-timing-function: cubic-bezier(0.16, 1, 0.3, 1), linear;
    transition-delay: 0s, 0.25s;
    left: -400px;
    visibility: hidden;

    ${({ displayed }) =>
        displayed &&
        css`
            left: 0;
            transition-timing-function: cubic-bezier(0.16, 1, 0.3, 1), linear;
            transition-delay: 0s, 0s;
            visibility: visible;
        `}

    ${({ bgColor, fontColor }) =>
        bgColor &&
        fontColor &&
        css`
            color: ${fontColor.startsWith('#') ? fontColor : `#${fontColor}`};
            background-color: ${bgColor.startsWith('#') ? bgColor : `#${bgColor}`};
        `}
`;
