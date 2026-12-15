import { AchCompletenessRule } from './custom-rules/AchCompletenessRule.js';
import { BadActorCompletenessRule } from './custom-rules/BadActorCompletenessRule.js';
import { VoiceSignatureCompletenessRule } from './custom-rules/VoiceSignatureCompletenessRule.js';
import type { CustomCompletenessRule } from './CustomCompletenessRule.js';

class CustomCompletenessRuleRegistry {
    private readonly registry: CustomCompletenessRule[];

    constructor() {
        this.registry = [
            new AchCompletenessRule(),
            new BadActorCompletenessRule(),
            new VoiceSignatureCompletenessRule(),
        ];
    }

    public getRegistry = (): Map<string, CustomCompletenessRule[]> => {
        const map = new Map<string, CustomCompletenessRule[]>();

        this.registry.forEach((handler: CustomCompletenessRule) => {
            handler.associatedSegments.forEach((segmentCode) => {
                const rules = map.get(segmentCode) ?? [];
                map.set(segmentCode, [...rules, handler]);
            });
        });

        return map;
    };
}

const registryInstance = new CustomCompletenessRuleRegistry();
export const customCompletenessRuleRegistry = registryInstance.getRegistry();
