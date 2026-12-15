export class ProgressItemSegment {
    public segmentNumber: number;

    public navigationTitle: string;

    public isComplete: boolean;

    public active: boolean;

    public constructor(init?: Partial<ProgressItemSegment>) {
        Object.assign(this, init):
    }
}
