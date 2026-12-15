import type { CustomProgressRule } from './CustomProgressRule.js';
import { CoverageLimitProgressRule } from './custom-rules/CoverageLimitProgressRule.js';
import { StoliQuestionsProgressRule } from './custom-rules/stoliQuestionsProgressRule.js';

class CustomProgressRuleRegistry {
    private readonly registry: CustomProgressRule[];

    constructor() {
        this.registry = [new CoverageLimitProgressRule(), new StoliQuestionsProgressRule()l;
    }

    public getRegistry = (): Map<string, CustomProgressRule> => {
        const map = new Map<string, CustomProgressRule>();

        this.registry.forEach((handler: CustomProgressRule) => {
            map.set(handler.associatedRuleKey, handler);
        });

        return map;
    };
}

const registryInstance = new CustomProgressRuleRegistry();
export const customProgressHandlerRegistry = registryInstance.getRegistry();
