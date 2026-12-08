/* eslint @typescript-eslint/no-unused-vars:0 */
import { Theme, CoreButton } from 'commonui';
import { Link } from 'react-router-dom';
import styled from 'styled-components';

const SCActions = styled.div`
  display: flex;
  align-items: center;
  gap: 6px;

  button {
    margin-right: 4px;
  }

  > * {
    margin-right: 4px;
  }

  button:last-child,
  > *:last-child {
    margin-right: 0;
  }
`;

// colors from material-ui
const purple = '#9c27b0';
const green = '#4caf50';
const blue = '#00acc1';
const orange = '#ff9800';
const red = '#f44336';

const Colors: Record<string, string> = {
  purple: '#9c27b0',
  green: '#4caf50',
  blue: '#00acc1',
  orange: '#ff9800',
  red: '#f44336',
  white: '#ffffff',
};

export const SCRightRow = styled.div`
  display: flex;
  flex-direction: row;
  justify-content: flex-end;
  align-items: center;
  margin-bottom: 12px;
`;

export const SCButton = styled(CoreButton)`
  border-color: ${({ color }: { color: string }): string =>
    color === 'transparent' ? 'transparent' : 'inherit'};
  background-color: ${({ color }: { color: string }): string =>
    color ? Colors[color] : 'initial'};
  color: ${({ color }: { color: string }): any =>
    color === 'transparent' ? 'inherit' : Theme.getColor('contrastWhite')};
  padding: 10px 24px;
  margin: 0.3125rem 1px;
  min-width: initial;
  font-size: 12px;
  font-weight: 600;
  max-width: 238px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  transition: box-shadow 180ms ease, opacity 180ms ease;

  &:hover {
    opacity: 0.94;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }

  &:focus-visible {
    outline: 2px solid ${blue};
    outline-offset: 2px;
  }

  svg {
    width: 18px;
    height: 18px;
    margin-right: 6px;
  }

  path {
    stroke: ${() => Theme.getColor('contrastWhite')};
  }

  div {
    display: flex;
    align-items: center;
  }
`;

const SCActionButton = styled.button<{ color: keyof typeof Colors }>`
  display: flex;
  justify-content: center;
  align-items: center;
  cursor: pointer;
  height: 36px;
  min-width: 36px;
  padding: 0;
  border: 1px solid transparent;
  background-color: ${({ color }) => (color ? Colors[color] : green)};
  color: ${Colors.white};
  border-radius: 50%;
  transition: border-color 180ms ease, box-shadow 180ms ease, opacity 180ms ease;

  &:focus,
  &:hover {
    border-color: rgba(0, 0, 0, 0.45);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }

  &:focus-visible {
    outline: 2px solid ${blue};
    outline-offset: 2px;
  }
`;

const SCActionButtonLink = styled(Link)<{ color: keyof typeof Colors }>`
  display: flex;
  justify-content: center;
  align-items: center;
  cursor: pointer;
  height: 36px;
  min-width: 36px;
  border: 1px solid transparent;
  background-color: ${({ color }) => (color ? Colors[color] : green)};
  color: ${Colors.white};
  text-decoration: none;
  border-radius: 50%;
  transition: border-color 180ms ease, box-shadow 180ms ease, opacity 180ms ease;

  &:focus,
  &:hover {
    border-color: rgba(0, 0, 0, 0.45);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }

  &:focus-visible {
    outline: 2px solid ${blue};
    outline-offset: 2px;
  }
`;

const SCHeader = styled.div`
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.01em;
`;

const SCText = styled.div`
  font-size: 14px;
  font-weight: 600;
`;

const SCStatus = styled(SCText)<{ status: string }>`
  color: ${({ status }) =>
    status === 'Active' ? green : Theme.getColor('contrastGreyscale04')};
`;

const SCPending = styled(SCText)<{ pending: boolean }>`
  color: ${({ pending }) => (pending ? orange : purple)};
`;

/**
 * Custom wrapper for commonui table
 * Allows content to flow out of td container
 */
const SCTableOverride = styled.div`
  table > tbody > tr > td {
    overflow: visible;
  }
`;

/**
 * Container for dynamic notifications above a table
 */
const SCNotificationContainer = styled.div`
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 120px;
`;

export {
  SCActions,
  SCActionButton,
  SCActionButtonLink,
  SCHeader,
  SCNotificationContainer,
  SCPending,
  SCStatus,
  SCTableOverride,
};
