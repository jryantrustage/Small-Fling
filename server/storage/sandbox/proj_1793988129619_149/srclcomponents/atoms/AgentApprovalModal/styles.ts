import { Theme } from 'commonui';
import styled from 'styled-components';

export const SCHeader = styled.h1`
    display: flex;
    align-items: center;
    margin: 0;
    padding: 0px 0px 20px 0px;
    line-height: 1.3;
`;

export const SCContent = styled.div`
    padding: 0px 12px;
    display: flex;
    flex-direction: column;
    gap: 14px;
`;

export const SCMessage = styled.div`
    ${Theme.getFontStyles('body1')};
    color: #262c30;
    line-height: 1.55;
`;

export const SCStatusContainer = styled.div`
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px 16px;
    border-radius: 10px;
    border: 1px solid #e2e8f0;
    background-color: #f8fafc;
`;

export const SCStatusIcon = styled.div<{ status: 'approved' | 'denied' }>`
    width: 24px;
    height: 24px;
    flex-shrink: 0;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: ${(props) => (props.status === 'approved' ? '#15803d' : '#b91c1c')};
    color: #ffffff;
    font-weight: 600;
`;

export const SCStatusText = styled.div<{ status: 'approved' | 'denied' }>`
    ${Theme.getFontStyles('title6')};
    font-weight: 500;
    color: ${(props) => (props.status === 'approved' ? '#15803d' : '#b91c1c')};
`;
