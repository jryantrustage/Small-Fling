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

const SCRightAlignedButton = styled(CoreButton)`
  position: absolute;
  right: 30px;
  top: -60px;
  z-index: 100;
  border-radius: 4px;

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

const SCCreateActionContainer = styled.div`
  text-align: right;
  flex-grow: 1;
`;

const SCCategoryHeaderContainer = styled.div`
  display: flex;
  align-items: center;
  padding-bottom: 10px;
`;

const SCCategoryHeaderItem = styled.div`
  padding-left: 20px;
`;

const SCCategoryHeaderLabel = styled.label`
  font-size: 16px;
  font-weight: 600;
`;

const SCCategoryContainer = styled.div`
  padding-bottom: 20px;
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

const SCValueInputContainer = styled.div`
  display: flex;
  align-items: center;

  & > :nth-child(n + 2) {
    padding-left: 10px;
  }
`;

const SCCard = styled.div`
  min-width: 1200px;
`;

const SCProductSubTypesContainer = styled.div`
  display: flex;
  align-items: center;
  gap: 10px;

  & > div:nth-child(2) {
    padding-bottom: 0px;
  }

  & > .MsCombobox {
    height: 34px;
    min-width: 170px;
  }

  & > div:nth-child(2) > button {
    height: 28px;
    white-space: nowrap;
  }
`;

export {
  SCButton,
  SCActionsContainer,
  SCCancelButton,
  SCValueInputContainer,
  SCCard,
  SCRightAlignedButton,
  SCCategoryHeaderContainer,
  SCCategoryContainer,
  SCCreateActionContainer,
  SCProductSubTypesContainer,
  SCCategoryHeaderLabel,
  SCCategoryHeaderItem,
};
