import React, { useState } from 'react';
import { FileText } from 'lucide-react';
import { Modal } from '../../ConfirmModal';
import { copyToClipboard } from '../../utils/dagDiagnostics';


export interface Node3bExtractedTextModalProps {
  isOpen: boolean;
  onClose: () => void;
  extractedText: string;
  linesCount: number;
  charCount: number;
  modelUsed: string;
}

export const Node3bExtractedTextModal: React.FC<Node3bExtractedTextModalProps> = ({
  isOpen,
  onClose,
  extractedText,
  linesCount,
  charCount,
  modelUsed
}) => {
  const [copied, setCopied] = useState(false);
  if (!isOpen) return null;

  const handleCopy = async () => {
    if (extractedText) {
      const ok = await copyToClipboard(extractedText);
      if (ok) {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <FileText size={16} color="var(--color-cyan)" />
          <span>DAG Node 3b: Local AI OCR Extracted Text</span>
        </div>
      }
      subtitle={`${linesCount || 0} lines · ${(charCount || 0).toLocaleString()} chars · ${modelUsed || 'MiniCPM-V (Ollama)'}`}
      confirmText={copied ? 'Copied!' : 'Copy to Clipboard'}
      cancelText="Close"
      onConfirm={handleCopy}
      maxWidth="700px"
    >
      <pre style={{
        background: 'var(--bg-main)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-md)',
        padding: '12px',
        maxHeight: '420px',
        overflowY: 'auto',
        fontFamily: 'var(--font-mono)',
        fontSize: '11px',
        color: 'var(--text-main)',
        lineHeight: 1.45,
        whiteSpace: 'pre-wrap',
        margin: 0,
        userSelect: 'text'
      }}>
        {extractedText || 'No text extracted yet'}
      </pre>
    </Modal>
  );
};

export { UniversalNodeConfigModal } from './UniversalNodeConfigModal';
export { Dag4OcrFullInspectorModal } from './Dag4OcrFullInspectorModal';
export type { Dag4OcrFullInspectorModalProps } from './Dag4OcrFullInspectorModal';
