import styled from 'styled-components';
import { PrimaryButton, Theme } from 'commonui';

export enum Colors {
  success,
  transparent,
}

const colors: Record<string, string> = {
  success: '#4caf50',
  transparent: 'transparent',
};

export const SCAdminNavBar = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 24px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.08);

  > span:first-child {
    font-size: 18px;
    font-weight: 500;
  }
`;

export const SCButton = styled(PrimaryButton)`
  border-color: ${({ color }: { color: string }): string =>
    color === 'transparent' ? 'transparent' : 'inherit'};
  background-color: ${({ color }: { color: string }): string =>
    color ? colors[color] : 'initial'};
  color: ${({ color }: { color: string }): any =>
    color === 'transparent' ? 'inherit' : Theme.getColor('contrastWhite')};
  padding: 10px 24px;
  margin: 0.3125rem 1px;
  min-width: initial;
  font-size: 12px;
  font-weight: 600;
  border-radius: 4px;
  transition: box-shadow 180ms ease, opacity 180ms ease;

  &:hover {
    opacity: 0.94;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }

  &:focus-visible {
    outline: 2px solid #00acc1;
    outline-offset: 2px;
  }

  svg {
    width: 18px;
    height: 18px;
    margin-right: 6px;
  }

  > div {
    display: flex;
    align-items: center;
  }
`;

export const SCLoaderContainer = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
`;
