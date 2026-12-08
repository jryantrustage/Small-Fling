import styled from 'styled-components';

export const SCContainer = styled.div`
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: stretch;
  min-height: 100vh;
  width: 100%;
  overflow-y: auto;
  background-color: #f8fafc;
`;

export const SCContent = styled.div`
  flex: 1;
  min-width: 0;
  overflow: auto;
  padding: 16px 24px;
`;

export const SCLoading = styled.div`
  width: 100%;
  height: 100%;
  min-height: 240px;
  display: flex;
  justify-content: center;
  align-items: center;
`;
