import { CoreButton } from 'commonui';
import styled from 'styled-components';

const SCButton = styled(CoreButton)`
  display: flex;
  align-items: center;
  justify-content: space-evenly;
  gap: 6px;
  margin: 10px;
`;

const SCRightAlignedButton = styled(CoreButton)`
  position: absolute;
  right: 30px;
  top: -60px;
  z-index: 100;
`;

const SCActionsContainer = styled.div`
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  padding-top: 12px;
`;

const SCCreateActionContainer = styled.div`
  display: flex;
  justify-content: flex-end;
  align-items: flex-end;
  flex-grow: 1;
`;

const SCCategoryHeaderContainer = styled.div`
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 12px;
  padding-bottom: 14px;
`;

const SCCategoryHeaderItem = styled.div`
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-left: 16px;
`;

const SCCategoryHeaderLabel = styled.label`
  font-size: 14px;
  font-weight: 500;
  color: #3c4858;
`;

const SCCategoryContainer = styled.div`
  padding: 16px 20px 24px;
  margin-bottom: 20px;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  background-color: #ffffff;
`;

const SCCancelButton = styled(CoreButton)`
  margin: 10px;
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
  padding: 8px 0;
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
