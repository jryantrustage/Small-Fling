import { InfoIcon, Markdown } from 'commonui';
import React from 'react';
import styled from 'styled-components';

const SCInfoIcon = styled(InfoIcon)`
  margin: 0 6px;
  vertical-align: middle;
`;

const SCMarkdown = styled(Markdown)`
  font-size: 13px;
  line-height: 1.5;
  color: #3c4858;

  h1,
  h2,
  h3 {
    font-size: initial;
    margin: 0 0 6px;
    line-height: 1.4;
    font-weight: bold;
  }
`;

interface Props {
  label: string;
  helpText?: string;
}

const SettingsInfoIcon: React.FC<Props> = ({ label, helpText }) =>
  helpText ? (
    <SCInfoIcon modalTitle={label} modalBody={<SCMarkdown text={helpText} />} />
  ) : null;

export default SettingsInfoIcon;
