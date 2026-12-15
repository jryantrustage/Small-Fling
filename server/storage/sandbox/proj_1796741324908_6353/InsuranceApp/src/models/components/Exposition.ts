import type { SubstitutionItem } from './SubstitutionItem.js';

export class Exposition {
    public order: number;

    public content: string;

    public substitutions?: SubstitutionItem[];
}
