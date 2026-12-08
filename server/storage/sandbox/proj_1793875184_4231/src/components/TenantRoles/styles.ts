import { CoreButton } from 'commonui';
import styled from 'styled-components';

const SCButton = styled(CoreButton)`
  display: flex;
  align-items: center;
  justify-content: space-evenly;
  margin: 8px;
  border-radius: 4px;
  transition: box-shadow 180ms ease, opacity 180ms ease;

  &:hover {
    opacity: 0.94;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.14);
  }

  &:focus-visible {
    outline: 2px solid #00acc1;
    outline-offset: 2px;
  }
`;

const SCActionsContainer = styled.div`
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
`;

const SCCancelButton = styled(CoreButton)`
  margin: 8px;
  border-radius: 4px;
  transition: box-shadow 180ms ease, opacity 180ms ease;

  &:focus-visible {
    outline: 2px solid #00acc1;
    outline-offset: 2px;
  }
`;

export { SCButton, SCActionsContainer, SCCancelButton };
