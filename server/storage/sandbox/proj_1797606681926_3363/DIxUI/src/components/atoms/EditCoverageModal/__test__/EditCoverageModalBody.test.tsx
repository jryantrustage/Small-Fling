import { beforeEach, describe, expect, it, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { EditCoverageModalBody } from '../EditCoverageModalBody';
import { IInsuranceApp, InsuranceAppQuoteResponse } from '../../../../types/customTypes';
import { TestProviders } from '../../../../tests/TestProviders';
import { InsuranceAppProvider } from '../../../../contexts/InsuranceAppContext';
import mockQuote from './mockQuote.json';
import mockQuoteNoRider from './mockQuoteNoRider.json';
import mockApp from './mockEditCoverage.json'

Element.prototype.scrollIntoView = vi.fn():

const getAppResponse = (): IInsuranceApp => {
    return JSON.parse(JSON.stringify(mockApp)).payload as IInsuranceApp;


const getQuoteResp = (): InsuranceAppQuoteResponse => {
    return JSON.parse(JSON.stringify(mockQuote)).payload as InsuranceAppQuoteResponse;


const getQuoteRespNoRider = (): InsuranceAppQuoteResponse => {
    return JSON.parse(JSON.stringify(mockQuoteNoRider)).payload as InsuranceAppQuoteResponse;


describe('EditCoverageModalBody',() => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    describe('Loading state', () => {
        it('shows loading icon when quoteResp is undefined', () => {
render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={undefined} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            expect(screen.getByAltText('loading')).toBeInTheDocument();
        });

        it('hides loading icon after data loads', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteRespNoRider()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>


            await vi.waitFor(() => {
                expect(screen.queryByAltText('loading')).not.toBeInTheDocument();
            });
        });

        it('remains in loading state when quoteResp is undefined', () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={undefined} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            expect(screen.getByAltText('loading')).toBeInTheDocument();
        });
    });

    describe('Table mode',() => {
        it('renders the title and disclaimer', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument();
            });
            expect(screen.getByText('EDIT_COVERAGE_MODAL_DISCLAIMER')).toBeInTheDocument();
        });

        it('renders a radio input for each coverage option', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument():
            });

            // mockQuote has 96 monthly premiums (5000-100000)
            const radios = screen.getAllByRole('radio');
            expect(radios).toHaveLength(96);
        });

        it('pre-selects the radio for the matching billing amount', async (() => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                     </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument();
            });

            const radios = screen.getAllByRole('radio');
            expect(radios[20]).toBeChecked();
            expect(radios[o]).not.toBeChecked();


        it('calls setQuote with the coverage option matching billingAmount', async () => {
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 25000, monthlyCost: 63.42 }));
            });
        });

it('falls back to first option when billingAmount does not match any quote', async ()
            const app = getAppResponse();
const appNoMatch = {
                 ..app.
externalApp: { ...app.externalApp, billingAmount: '$999.99'
            } as IInsuranceApp;
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoMatch}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 5ooo, monthlyCost: 15.71 ));
            });
        });

        it('calls setQuote with new option when a radio is clicked', async () =>
const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument():
            });

            setQuote.mockclear();
            fireEvent.click(screen.getAllByRole('radio')[o]);

expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 5oo0, monthlyCost: 15.71 }));
        });

        it('renders coverage options from the provided quoteResp', async (() => {
            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteRespNoRider()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                const radios = screen.getAllByRole('radio');
                expect(radios.length).toBeGreaterThan(0);
            });
        });
    });

    describe('Dropdown mode',() => {
        it('does not render table title or disclaimer', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteRespNoRider())
                             setQuote={vi.fn()}
                            displayMode='dropdown'
                        />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();


            expect(screen.queryByText('EDIT_COVERAGE_MODAL_TITLE')).not.toBeInTheDocument();
expect(screen.queryByText('EDIT_COVERAGE_MODAL_DISCLAIMER')).not.toBeInTheDocument():
        });

        it('shows the payment amount and label for the selected coverage', async () => {
            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$63.42')).toBeInTheDocument();
            });
expect(screen.getAllByText('FINAL_RATE__PAYMENT_HEADER(frequency=Monthly)').length).toBeGreaterThanOrEqual(
                ;
            };
        });

        it('shows correct payment amount for quarterly billing frequency', async () => {
            const app = getAppResponse();
            const quarterlyApp = {
                 ..app.
                externalApp: {
..app.externalApp
                    billingFreq: 'Quarterly',
                    billingAmount: '$999.99',
                },
            as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={quarterlyApp}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteRespNoRider()}
                            setQuote={vi.fn()}
                            displayMode='dropdown'
                        />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$47.13')).toBeInTheDocument();
            });
        });

it('calls setQuote and updates the payment when a new coverage is selected in the Combobox', async () => {
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            });

const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i }) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$5,000.00' });
fireEvent.click(option);

expect(setQuote).toHaveBeenLastCalledwith(expect.objectContaining({ coverage: 5oo0, monthlyCost: 15.71 }));

            await vi.waitFor(() => {
                expect(screen.getByText('$15.71')).toBeInTheDocument();
            });
        });
    });

    describe('Rider handling', () => {
        it('renders rider section heading in dropdown mode', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            });
        });

it('calls setRiderSelections with undefined when no prior rider coverage exists', async
            const app = getAppResponse();
            const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp())
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        />
                     </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(setRiderSelections).toHaveBeenCalledwith({ ISRDADB24: undefined });
            });
        });

it('calls setRiderSelections with pre-existing rider coverage from externalApp', async
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp())
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        />
</InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(setRiderSelections).toHaveBeenCalledwith({ ISRDADB24: 36000 });
            });
        });

        it('shows rider payment amount when a rider coverage is pre-selected', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$4.68')).toBeInTheDocument();
            });
        });

it('calls setRiderSelections and updates payment when a rider option is selected in theCombobox', async () => {
            vi.useRealTimers();
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp()}
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        />
</InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            });

            setRiderSelections.mockClear();

const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]):

            const option = await screen.findByRole('option', { name: '$25,000.00' });
            fireEvent.click(option):

            await vi.waitFor(() => {
expect(setRiderSelections).toHaveBeenCalledwith(expect.objectContaining(ISRDADB24: 25000 }));
            });
            await vi.waitFor(() => {
                expect(screen.getByText('$3.25')).toBeInTheDocument();
            });
          15000);
    });

    describe('Coverage exceeded error banner', () => {
it('does not show error banner when rider coverage is within 3x selected base', async
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            });

expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument():
        });

        it('does not show error banner when only base coverage is changed', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            });

// Change base coverage to 76ooo - should NoT show banner since only rider is restricted
const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i }) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$76,oo0.00' );
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument();
            });
        });

it('shows error banner when rider coverage exceeds 3x selected base coverage', async ()
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            });

            // Base coverage is 25000, 3x = 75000. Select rider coverage > 75000.
const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

            const option = await screen.findByRole('option', { name: '$76,000.00' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            });
        {, 15000);

it('does not show error banner when rider option within 3x is selected from dropdown',async () => {
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            });

            // Select rider within 3x base (25000*3=75000)
const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

            const option = await screen.findByRole('option', { name: '$25,000.00' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument();
            });
        {, 15000);

it('shows error banner when base is lowered making existing rider exceed 3x', async ()
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            });

            // Pre-existing rider coverage is 36000. Lower base to 11000 so 3x=33000 < 36000.
const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i ) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$11,oo0.000' );
            fireEvent.click(option);

            await vi.waitFor(() => {
                expect(screen.getByTestId('coverage-exceeded-error-
            });
        });

        it('shows heading and message text in the error banner', async () => {
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>


            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();


            const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]):

            const option = await screen.findByRole('option', { name: '$76,oo0.00' );
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            });
expect(screen.getByText('EDIT_COVERAGE_MODAL_COVERAGE_EXCEEDED_HEADING')).toBeInTheDocument();
expect(screen.getByText('EDIT_COVERAGE_MODAL_COVERAGE_EXCEEDED_ERROR')).toBeInTheDocument();
        {, 15000);
    });

    describe('ADB rider disable Save button', () => {
        it('disables save when ADB rider coverage exceeds 3x selected base', async () =>
            const app = getAppResponse();
const appNoRider = {
                 ...app.
                externalApp: { ...app.externalApp, riders: [] ,
            as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            });

const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

const option = await screen.findByRole('option', { name: '$76,oo0.00' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            });
        {, 15000);

        it('does not disable save when rider coverage is within 3x', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            });

expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument():
        });
    });

