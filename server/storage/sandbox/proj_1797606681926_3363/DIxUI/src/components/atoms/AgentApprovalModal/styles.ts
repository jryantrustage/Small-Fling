import  Theme } from 'commonui'
import styled from 'styled-components';

export const SCHeader = styled.h1
    display: flex;
    padding: 0px Opx 24px 0px;
`;

export const sccontent = styled.div
    padding: Opx 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;


export const scMessage = styled.div'
    ${Theme.getFontstyles('body1')};
    color: #262c30;
    line-height: 1.5;


export const scstatusContainer = styled.div
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px;
    border-radius: 8px;
    background-color: #f8f9fa;


export const ScstatusIcon = styled.div<{ status: 'approved' I 'denied' }>'
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: ${(props) => (props.status === 'approved' ? '#28a745' : '#dc3545')};
    color: white;
    font-weight: bold;


export const ScstatusText = styled.div<{ status: 'approved' I 'denied' }>'
    ${Theme.getFontstyles('title6')};
    font-weight: 500;
    color: ${(props) => (props.status === 'approved' ? '#28a745' : '#dc3545')};

