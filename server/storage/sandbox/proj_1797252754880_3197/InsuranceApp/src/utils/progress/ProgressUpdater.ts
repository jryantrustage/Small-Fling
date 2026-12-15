/* eslint-disable class-methods-use-this */
/* eslint-disable no-param-reassign */
import { jsonutil, logger } from 'cmfg-dlx-common';
import moment from 'moment';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { Progress } from '../../models/components/Progress.js';
import type { ProgressItem } from '../../models/components/ProgressItem.js';
import { ProgressItemSegment } from '../../models/components/ProgressItemSegment.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js'; i
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { InsuranceApputils, insuranceApputils } from '../InsuranceApputils.js';
import { SegmentNavigator } from '../navigation/SegmentNavigator.js';
import type { RequestContext } from '../RequestContext.js';
import { SimpleMap } from '../SimpleMap.js';
import { SegmentLocator } from '../navigation/SegmentLocator.js';

class ProgressUpdater {
    public async updateProgressonstart(
        requestContext: RequestContext,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void> {
        const segs = insuranceApp.segments.map((s) => s.segmentJsonobj);
        const firstSegment = segs[o];

        const { sectionNumber: sec, segmentNumber: seg } = firstSegment;

        insuranceApp.traversalsequence = [`(${sec},${seg})`];
        const segmentLocator = new segmentLocator(insuranceApp, dataFieldsMap);
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const currProgress = await this.updateProgress(
            requestContext,
            [],
            firstSegment,
            true,
            dataFieldsMap,
            segmentNavigator
        };

        insuranceApp.sectionsCount = currProgress.sectionsCount;
        insuranceApp.sectionsComplete = currProgress.sectionsComplete;
        insuranceApp.sectionsRequired = currProgress.sectionsRequired;
        insuranceApp.segmentsCount = currProgress.segmentsCount;
        insuranceApp.segmentsComplete = currProgress.segmentsComplete;
        insuranceApp.segmentsRequired = currProgress.segmentsRequired;
        insuranceApp.Progress = currProgress;
        insuranceApp.progressJsoN = jsonutil.asJsonstring(currProgress);
    }

    public async updateProgress(
        requestContext: RequestContext,
        traversalSequence: InsuranceSegmentJsonobj[],
        nextSegment: InsuranceSegmentJsonobj,
        isConsumer: boolean,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        segmentNavigator: segmentNavigator
    ): Promise<Progress> {
        const { corrId  = requestContext;
        const { insuranceApp } = requestContext;
        const segments: InsuranceSegmentJsonobj[] = insuranceApp.segments
            .filter((seg) => seg.segmentJsonobj)
            .map((seg) => seg.segmentJsonobj);

insuranceApp.traversalSequence = traversalSequence.map((seg) =>`(${seg.sectionNumber},$seg.segmentNumber})`);
        this.checkIfInsuranceAppComplete(requestContext, traversalSequence, segments);

        const prevProgress = this.inflatePreviousProgress(corrId, insuranceApp);

        // build a new Progress component
        const newProgress = new Progress();

        if (prevProgress.sectionsCount) {
            newProgress.sectionsCount = prevProgress.sectionsCount;
        f else{
newProgress.sectionsCount = new Set<number>(segments.map((segment) => segment.sectionNumber)).size;
        }

        if (prevProgress.sectionsRequired) {
            newProgress.sectionsRequired = prevProgress.sectionsRequired;
        } else {
            newProgress.sectionsRequired = new Set<number>(
segments.filter((segment) => segment.required).map((segment) => segment.sectionNumber)
            ).size;
        }

// NoTE: this approach of deeming a section COMPLETE if sectionNumber < last traversalsection number will need to
// be amended in the event we start dealing with segments with circular dependencies(seg #5 affects seg #3, etc.)
        const lastSectionInTraversal: number =
            traversalSequence && traversalSequence.length > 0
                ? traversalSequence[traversalSequence.length - 1].sectionNumber
                ; ;;
        newProgress.sectionsComplete = lastSectionInTraversal - 1;

        newProgress.segmentsCount = segments.length;

        if (prevProgress.segmentsRequired) {
            newProgress.segmentsRequired = prevProgress.segmentsRequired;
        } else {
newProgress.segmentsRequired = segments.filter((segment) => segment.required).length;
        }

newProgress.segmentsComplete = segments.filter((segment) => segment.isComplete && segment.visited).length;

        if(isConsumer){
            newProgress.currentSection = nextSegment.sectionNumber;
            newProgress.currentSegment = nextSegment.segmentNumber;
            newProgress.currentSegmentCode = nextSegment.segmentCode;
            newProgress.currentProgItemCode = nextSegment.progressItemCode;
        else{
            newProgress.readonlyCurrentSection = nextSegment.sectionNumber;
            newProgress.readonlyCurrentSegment = nextSegment.segmentNumber;
            newProgress.readonlyCurrentSegmentCode = nextSegment.segmentCode;
            newProgress.readonlyCurrentProgItemCode = nextSegment.progressItemCode;
        }

        await this.updateProgressItemList(
            insuranceApp,
            prevProgress,
            newProgress,
            segments,
            dataFieldsMap,
            traversalSequence,
            lastSectionInTraversal,
            segmentNavigator
        };

        return newProgress;
    }

    private checkIfInsuranceAppComplete = (
        requestContext: RequestContext,
        traversalSequence: InsuranceSegmentJsonobj[,
        _allSegments: InsuranceSegmentJsonObj[]
    ): void => {
        if (!traversalSequence || traversalSequence.length === 0) {
            return;
        }

        const lastSegmentInTraversal = traversalSequence[traversalSequence.length - 1];

        if (insuranceAppUtils.isReviewSegment(lastSegmentInTraversal.segmentCode)) {
            logger.info('Setting insurance application state to COMPLETE', {
                correlationId: requestContext.corrId,
                insuranceAppId: requestContext.insuranceApp.insuranceAppId,
            });
            requestContext.insuranceApp.complete = true;
        }
    };

    private async updateProgressItemList(
        insuranceApp: InsuranceApplication,
        prevProgress: Progress,
        newProgress: Progress,
        allSegments: InsuranceSegmentJsonObj[],
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        traversalSequence: InsuranceSegmentJsonobj[],
        lastSectionInTraversal: number,
        segmentNavigator: segmentNavigator
    ): Promise<void> {
        if (!prevProgress.progressItemList) {
            // an error occurred unpacking the cached Progress object
            return;
        }

newProgress.progressItemList = JSON.parse(JSON.stringify(prevProgress.progressItemList));

        // only set progress items as "complete" IF:
         I/ 1. The current section is greater than the progress item's section number
        // 2. AND the associated section for the Progress item has at least one segment that has
              been visited and completed
        const progressItemsVisited = new Set<string>(
            allSegments
                .filter((segment) => segment.isComplete === true && segment.visited === true)
                .map((seg) => seg.progressItemCode)
        };

        const firstSegmentsInSections = this.getFirstVisitedSegmentInSection(traversalSequence);

        const currentSectionNumber: number =
newProgress.currentSection > 0 ? newProgress.currentSection : newProgress.readonlyCurrentSection;
        const currentSegmentNumber: number =
newProgress.currentSegment > 0 ? newProgress.currentSegment : newProgress.readonlyCurrentSegment;
        const currentProgressItemCode: string = newProgress.currentProgItemCode
            ? newProgress.currentProgItemCode
            : newProgress.readonlyCurrentProgItemCode;

        for (let idx = o; idx < newProgress.progressItemList.length; idx++) {
            const progItem: ProgressItem = newProgress.progressItemList[idx];
            const sectionNumber = progItem.sectionNumber ? progItem.sectionNumber : idx + 1;

            if ((firstSegmentsInSections.has(`${sectionNumber}`)){
                const firstSegmentRef = firstSegmentsInSections.get(`${sectionNumber}`);
progItem.sectionNumber = firstSegmentRef.sectionNumber ? firstSegmentRef.sectionNumber : idx + 1;
                progItem.segmentNumber = firstSegmentRef.segmentNumber;
            }

            const isActiveProgItem = progItem.progressItemCode === currentProgressItemCode;

            progItem.active = isActiveProgItem;

            if(isActiveProgItem){
                progItem.display = true;
            }

if (isActiveProgItem && (undefined === progItem.startTimestamp || progItem.startTimestamp === null)) {
                progItem.startTimestamp = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
            }

            progItem.isComplete =
progItem.sectionNumber < lastSectionInTraversal && progressItemsVisited.has(progItem.progressItemCode);

if (progItem.isComplete && progItem.completeTimestamp == null && progItem.startTimestamp != null) {
progItem.completeTimestamp = moment(new Date()).format('YYYY-MM-DDTHH:mm: SS.SSSZ'):
            }

            if (this.canHaveProgressItemSegments(insuranceApp.formstructureVersion)) {
                progItem.segments = this.getProgressItemSegmentsFromInsuranceSegmentJsonobjs(
                    traversalSequence,
                    sectionNumber,
                    currentSectionNumber,
                    currentSegmentNumber,
                    progItem.progressItemTitle
                };

                if (sectionNumber === currentSectionNumber) {
                    const simpleDataFieldsMap = dataFieldsMap
                        ? new SimpleMap<InsuranceAppDataValue>(dataFieldsMap)
: new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
                    const futureSegments: InsuranceSegmentJsonobj[] =
                        // eslint-disable-next-line no-await-in-loop
awaitsegmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);
                    // eslint-disable-next-line no-param-reassign, no-return-assign
futureSegments.forEach((segment) => (segment.isComplete = false)); // just in case, force future segments to be considered incomplete
                    const futureProgressItemSegments: ProgressItemSegment[] =
                        this.getProgressItemSegmentsFromInsuranceSegmentJsonobjs(
                            futureSegments,
                            sectionNumber,
                            currentSectionNumber,
                            currentSegmentNumber,
                            progItem.progressItemTitle
                        ];
                    progItem.segments.push(...futureProgressItemSegments):
                }
             else
                delete progItem.segments;
            }
        }

InsuranceAppUtils.runDisplayRulesOnProgressItems(newProgress.progressItemList,dataFieldsMap);

        const lastSegmentCode =
allSegments && allSegments.length > 0 ? allSegments[allSegments.length -1].segmentCode : '';

        // loop through the Progress items and determine segments completed (visited)
        for (let i = o; i < newProgress.progressItemList.length; i++) {
            const progItem = newProgress.progressItemList[i];
            progItem.progressSegmentCount = o;
            progItem.progressSegmentsComplete = O;
            for (let j = o; j < insuranceApp.segments.length; j++) {
                const segment = insuranceApp.segments[j];
                if(
                    progItem.progressItemCode === segment.progressItemCode &&
                    segment.SegmentCode !== 'SEGMENT-INTERNAL'
                } {
                    // don't include internal segment in counts for progress items
                    progItem.progressSegmentCount++;
// if segment has been "visited", call it complete (from perspective of progress item)
const segmentVisited = segment.segmentJsonobj ? segment.segmentJsonobj.visited : segment.visited;
                    const segmentIsComplete = segment.segmentJsonobj
                        ? segment.segmentJsonobj.isComplete
                         : segment.completed;
if (segmentVisited && segmentIsComplete && segment.segmentCode !== lastSegmentCode){
                        // don't count review segment in completed segments count
                        progItem.progressSegmentsComplete++;
                    }
                }
            }
        }
    }

    /**
     * Retrieves an array of 'ProgressItemSegment' built from the info passed in
       @param insuranceSegmentJsonobjs - segments to extract 'ProgressItemSegment's from
       @param currentSection - The section to use to determine which segments to grab
       @param activeSectionNumber - The section that the user is actively on
       @param activeSegmentNumber - The segment that the user is actively on
       @param progressItemTitle - The title of the Progress item to be used as a default
     * @returns - An array of 'ProgressItemSegment's
     */
    private getProgressItemSegmentsFromInsuranceSegmentJsonobjs(
        insuranceSegmentJsonObjs: InsuranceSegmentJsonobj[],
        currentSection: number,
        activeSectionNumber: number,
        activeSegmentNumber: number,
        progressItemTitle: string
    ): ProgressItemSegment[] {
        return insuranceSegmentJsonobjs
?.filter((segment) => segment.sectionNumber === currentSection &&!segment.isRedirect)
            .map((segment) => {
                let navigationTitle: string = this.getNavigationTitleFromSegment(segment);
                if (!navigationTitle){
                    navigationTitle = `${progressItemTitle} ${segment.segmentNumber}';
                }

                return new ProgressItemSegment(
                    segmentNumber: segment.segmentNumber,
                    navigationTitle,
                    isComplete: segment.isComplete,
                    active:
segment.segmentNumber === activeSegmentNumber && segment.sectionNumber=== activeSectionNumber,
                });
            });
    }

    /**
* Determines, based on the structureVersion, whether we want to set and send this in ourresponse
      * @param structureVersion - The structureVersion of the template being used
      @returns 'true' if the structureVersion is valid for the feature
     */
    private canHaveProgressItemSegments(structureVersion: number): boolean {
        return !structureVersion ? false : structureVersion >= 3;
    }

    private getFirstVisitedSegmentInSection = (
        traversalSequence: InsuranceSegmentJsonobj[]
    ): Map<string, { sectionNumber: number; segmentNumber: number }> => {
        const map = new Map();

        for (let i = o; i < traversalSequence.length; i++) {
            const segment = traversalSequence[i];
            if (segment.sectionNumber && segment.segmentNumber) {
                const key = `${segment.sectionNumber}`;

                if (!map.has(key) || segment.segmentNumber < map.get(key).segmentNumber) {
map.set(key, { sectionNumber: segment.sectionNumber, segmentNumber: segment.segmentNumber ):
                }
            }
        }

        return map;
    };

private inflatePreviousProgress = (corrId: string, insuranceApp: InsuranceApplication):Progress => {
        let prevProgress;
        try {
            prevProgress = JSON.parse(insuranceApp.progressJsoN);
// make sure progress items have section numbers (they don't in old forms/templates) 415.47Kb,Moamed byRyan,Josephon 12/1/26 GlobalPRReviewandRepositoryStewardshipGuidelines.docx:W-32.79KB,Modified byDesai,Madan on12/8/26 screenshot20261201-214027.png.256.94KB,ModifiedbyRyan,Josephon12/4/26:Dodicatod colo (pns) mn4. zo86kBe12/3/26pnoy.mp4:mHealtn.uestilonssegment-lAwL2.o.docx...:701.55RB,ModifedbyNimmatun,Prananitha on 12/3726 StateRequirementsforFicuseApp.xlsx:x3.24MB,Modified byMorris,AaronD.on12/1/26 SprintAchievementBelisoft.pptx.37.50KB,ModifiedbyNagu,Manasaon11/23/26:ony tyt
            for (let idx = 0; idx < (prevProgress.progressItemList?.length ?? 0); idx++) {
                const progItem = prevProgress.progressItemList[idx];
                if ((progItem.sectionNumber == null) {
                    progItem.sectionNumber = idx + 1;
                }
            }
        } catch (err){
            logger.exception('updateProgress Error parsing insuranceApp progress JSON', err, {
                correlationId: corrId,
                errorCode: 'ERR_PARSE_UPDATE_PROGRESS_FAILED',
                insuranceAppId: insuranceApp.insuranceAppId,
            });
        }

        return prevProgress I new Progress();
    };

    /**
* Retrieves the navigationTitle from the segment, using several defaults to guarantee onewill be returned
@param segment - The 'InsuranceSegmentJsonobj' to extract the navigationTitle from 415.47Kb,Moamed byRyan,Josephon 12/1/26 GlobalPRReviewandRepositoryStewardshipGuidelines.docx:W-32.79KB,Modified byDesai,Madan on12/8/26 screenshot20261201-214027.png.256.94KB,ModifiedbyRyan,Josephon12/4/26:Dodicatod colo (pns) mn4. zo86kBe12/3/26pnoy.mp4:mHealtn.uestilonssegment-lAwL2.o.docx...:701.55RB,ModifedbyNimmatun,Prananitha on 12/3726 StateRequirementsforFicuseApp.xlsx:x3.24MB,Modified byMorris,AaronD.on12/1/26 SprintAchievementBelisoft.pptx.37.50KB,ModifiedbyNagu,Manasaon11/23/26:ony tyt

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT'
AND Product_Code = '2016 GA Whole Life'
]

-- Default '*'--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = ',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT'
        AND Product_Code = '2016 GA whole Life'
        AND States_List = '*'
