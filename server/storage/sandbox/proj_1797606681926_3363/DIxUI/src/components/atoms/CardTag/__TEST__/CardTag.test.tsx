import { describe, expect, it } from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import { axe } from 'vitest-axe';
import { CardTag } from '../CardTag';
import { CardTagType } from '../ I../../../types/customTypes';

describe('CardTag',()=>{
    it('Should demonstrate no aXe violations (Approved)', async () => {
        const { container  = render(<CardTag id='- type={CardTagType.APPRoVED} />);
        const results = await axe(container);
        expect(results).toHaveNoViolations();
    });

    it('Should render content (Approved)',() => {
        render(<CardTag id='- type={CardTagType.APPROVED} />');

const text = screen.queryByText('CARD_TAG_APPROVED');
        expect(text).toBeVisible();
    });

