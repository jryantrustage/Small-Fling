/** @param {string} value */
function escapeData(value) {
    return value
        .replaceAll('%', '%AZP25')
        .replaceAll('\r', '%0D')
        .replaceAll('\n', '%0A');
}

/** @param {string | number} value */
function escapeProperty(value) {
    return escapeData(String(value))
        .replaceAll(';', '%3B')
        .replaceAll(']', '%5D');
}

/**
 * @param {import('eslint').ESLint.LintResult[]} results
 * @returns {string}
 */
export default function format(results) {
    const lines = [];
    let hasWarnings = false;
    let hasErrors = false;

    for (const result of results) {
        for (const message of result.messages) {
            hasWarnings ||= message.severity === 1;
            hasErrors ||= message.severity === 2;
            const properties = [
                `type=${message.severity === 2 ? 'error' : 'warning'}`,
                `sourcepath=${escapeProperty(result.filePath)}`,
            ];

            if (message.line > 0) {
                properties.push(`linenumber=${escapeProperty(message.line)}`);
            }
            if (message.column > 0) {
                properties.push(`columnnumber=${escapeProperty(message.column)}`);
            }
            if (message.ruleId != null) {
                properties.push(`code=${escapeProperty(message.ruleId)}`);
            }

            lines.push(
                `##vso[task.logissue ${properties.join(';')};]${escapeData(message.message)}`,
            );
        }
    }

    if (hasWarnings && !hasErrors) {
        lines.push(
            '##vso[task.complete result=SucceededWithIssues;]Lint completed with warnings.',
        );
    }

    return lines.join('\n');
}
