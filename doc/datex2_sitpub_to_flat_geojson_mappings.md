
# Flattening DATEX2 SituationPublications

For a number of uses cases, a flat representation of DATEX2 SituationPublications is helpful.

The flat, denormalized representation we propose in this mapping can be useful in a number of use cases:
* compact transmission of large number of situations and situations records, e.g. in parquet format
* as result of a normalization of different DATEX2 Profiles
* easier publication and consumption of the data for visualisation (e.g. via GIS systems), statistics and other use cases

This document describes the mappings we suggest.

## General thoughts
The DATEX2 siutation data model makes heavy use of inheritance to describe different kinds of situations and their specific properties.

When flattening, we suggest to apply a single table inheritance approach and map all situation records subtypes to a single table, using the situationrecord type as discriminating property, which decides which properties are relevant for the specific sitation record.

In addition to inheritance, DATEX2 uses composition and various 1:n relationships (e.g. for validityPeriods, etc).
For some, in currently used profiles or published data, maximum occurences are 1, thus effectivly resulting in 1:1 relations which can be flattened. Others are effectivly have multiple values. For these, we suggest to keep them as properties of type JSON-Array.

## GeneralPublicComments / NonGeneralPublicComments
DATEX2 v2 supports textual description of various aspects of SituationRecords via GeneralPublicComments which have a commentType describing the aspect the text value relates to.
However, the predefined commentTypes in DATEX2v2 are limited and have been extended by profiles like the German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) via an extension and `commentType2`.

We suggest to map a couple of common commentTypes to explicit properties:

* `roadworksType`
* `roadworksName`
* `trafficInformation`
* `description`
* `routeRecommendations` (an array of multiple `routeRecommendation` comments )

For now, we tend to ignore the commentType `other`, as it's used differently by different publications.

Note also, that general public comments and non general public comment are multi lingual strings. 
Current German situation publications only publish their comments in German, so we stick to simple string values, except for routeRecommendations, which may occur multiple times for different detour routes.

In case either multiple languages or variable commentTypes should be supported, `generalPublicComment`s and `nonGeneralPublicComment`s might be published as additional properties of type `object`.

## Ignored properties

A couple of potential properties in situations/situation records currently seems to be unused by the data providers we evaluated. To stay aware if this changes, we suggest to implement non-failing warnings in case they are used in future, so we can reconsider if they need to be included in the mapping. Another option could be to adapt a JSON schema to reflect the profiles we expect and report. 

For now, we ignore the following extensions, as they seem to be unused in the feeds we encountered (this however should be validated, e.g. by an adapted schema):

* `roadOrCarriagewayOrLaneManagementExtension`
* `generalInstructionOrMessageToRoadUsersExtension`
* `environmentalObstructionExtension`

Another property we currently have not seen used in the analysed feed is `impactOnOppositeDirection`. When both directions are concerned, this seems to be usually represented by another situtation record.

## Location References

Most `SituationPublication`  feeds we encountered  provide WGS84 / ETRS89 coordinates, which we use as geometries per situationRecord. Currently, `datex2-xml2json` doesn't support `OpenLR`.


## Validity

Validity of situation records is defined by an overall time (whose overall end time may be unset/unknown)
and optional validPeriods, which might be intersected by valid periods (potentially recurring) with the complement of exception periods (also potentially recurring).

DATEX II allows a rather flexible specification of such periods. For human consumers, these should usually be converted/compressed to some understandable textual descriptions.

validPeriods may or may not be expressed in OSM OpeningHours format. Doing so is left to consumers of the data.

## SituationRecords Mapping

The following table describes the mapping we recommend to map DATEX2 situation publications to a flat table structure:


Level       |Path                                   | Suggested attribute name | Type | Comment |
------------|---------------------------------------|--------------------------|------|---------|
Publication | publicationTime                       | publicationTime | TIMESTAMP WITH TIME ZONE | |
Publication | publicationCreator/nationalIdentifier | publicationCreator | VARCHAR | |
Situation   | id                                    | situationId | VARCHAR | |
Situation   | situationVersionTime                  | situationVersionTime | TIMESTAMP WITH TIME ZONE | |
Situation   | headerInformation/confidentiality     | confidentiality | VARCHAR | |
Situation   | headerInformation/informationStatus   | informationStatus| VARCHAR | |
Situation   | overallSeverity                       | overallSeverity| VARCHAR | |
Situation   | situationExtension/situationExtended/overallSituation/roadworksName| overallSituationRoadworksName | VARCHAR | German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
Situation   | situationExtension/situationExtended/overallSituation/validity/validityStatus| overallSituationValidityStatus | VARCHAR |  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
Situation   | situationExtension/situationExtended/overallSituation/validity/validityTimeSpecification/overallStartTime| overallSituationStartTime |  TIMESTAMP WITH TIME ZONE |  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
Situation   | situationExtension/situationExtended/overallSituation/validity/validityTimeSpecification/overallEndTime| overallSituationEndTime |  TIMESTAMP WITH TIME ZONE |  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension |
SituationRecord | id                                | id | VARCHAR | |
SituationRecord | version                           | version| VARCHAR | |
SituationRecord | situationRecordCreationTime       | situationRecordCreationTime | TIMESTAMP WITH TIME ZONE | |
SituationRecord | situationRecordVersionTime        | situationRecordVersionTime | TIMESTAMP WITH TIME ZONE | |
SituationRecord | probabilityOfOccurrence           | probabilityOfOccurrence| VARCHAR | |
SituationRecord | generalPublicComment of commentType='description' OR commentType2='trafficInformation'| description | VARCHAR |
SituationRecord | generalPublicComment of commentType2='roadworksType'| roadworksType | VARCHAR | originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension
SituationRecord | generalPublicComment of commentType2='roadworksName'| roadworksName | VARCHAR | originates from German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension
SituationRecord | generalPublicComment of commentType2='heavyDutyTransportRestriction'| heavyDutyTransportRestriction | VARCHAR | originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension
SituationRecord | generalPublicComments of commentType2='routeRecommendation'| routeRecommendations | Array of VARCHAR | originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension
SituationRecord | type                              | type | VARCHAR| |
SituationRecord | complianceOption                  | complianceoption| VARCHAR| |
SituationRecord | applicableForTrafficDirection     | applicableForTrafficDirection| VARCHAR| |
SituationRecord | placesAtWhichApplicable           | placesAtWhichApplicable| VARCHAR| |
SituationRecord | cause/managedCause/objectReference/id  | cause| VARCHAR| Note: BEMaS apparently one uses managedCause, that might be different for other publications |
SituationRecord | impact/numberOfOperationalLanes | numberOfOperationalLanes | INT ||
SituationRecord | impact/numberOfLanesRestricted | numberOfLanesRestricted | INT ||
SituationRecord | impact/residualRoadWidth | residualRoadWidth | DOUBLE ||
SituationRecord | impact/trafficConstrictionType | trafficConstrictionType | VARCHAR ||
SituationRecord | impact/impactExtended/laneRestriction/lane/laneUsage | laneUsage | VARCHAR ||
SituationRecord | impact/laneRestriction | laneRestriction | VARCHAR ||
SituationRecord | impact/impactExtended/laneStatusCoded | laneStatusCoded | VARCHAR |originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
SituationRecord | situationRecordExtension/situationRecordExtended/extendedLaneStatusCoded | extendedLaneStatusCoded | VARCHAR |originates from BEMaS|
SituationRecord | impact/impactExtended/hardShoulderStatus | hardShoulderStatus | VARCHAR |originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
SituationRecord | impact/impactExtended/residualHeight | residualHeight | DOUBLE |originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
SituationRecord | impact/impactExtended/maxVehicleWeight | maxVehicleWeight | DOUBLE |originates from  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension|
SituationRecord | impact/capacityRemaining | capacityRemaining | INT ||
SituationRecord | locationReference/supplementaryPositionalDescription/carriageway[0]/originalNumberOfLanes | originalNumberOfLanes | INT | Note: in DATEXII v2, originalNumberOfLanes is a property of impact, in v3 it moved to carriageway. We assume a single carriageway object at most!|
SituationRecord | numberOfObstructions              | numberOfObstructions | INT | (No example found yet)|
SituationRecord | forVehiclesWithCharacteristicsOf  | forVehiclesWithCharacteristicsOf | JSON-Array | |
SituationRecord | validity/validityStatus           | validityStatus| VARCHAR | https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Common/pkg/Enumerations/enum/ValidityStatusEnum
SituationRecord | validity/validityTimeSpecification/overallStartTime  | overallStartTime | TIMESTAMP WITH TIME ZONE ||
SituationRecord | validity/validityTimeSpecification/overallEndTime    | overallEndTime| TIMESTAMP WITH TIME ZONE ||
SituationRecord | validity/validityTimeSpecification/validPeriods    | validPeriods| JSON-Array | see https://datexbrowserv34.tamtamresearch.com/#/class/ns/Common/pkg/Classes.Validity/cls/OverallPeriod/aggregation/validPeriod|
SituationRecord | validity/validityTimeSpecification/exceptionPeriods  | exceptionPeriods| JSON-Array | see https://datexbrowserv34.tamtamresearch.com/#/class/ns/Common/pkg/Classes.Validity/cls/OverallPeriod/aggregation/exceptionPeriod|
SituationRecord | subjects/subjectTypeOfWorks       | subjectTypeOfWorks | VARCHAR |Note: schema allows multiple values, usually only one is declared. For values see https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Situation/pkg/Enumerations/enum/SubjectTypeOfWorksEnum |
SituationRecord | severity                          | severity | VARCHAR ||
SituationRecord | applicableForTrafficType          | applicableForTrafficType | JSON-Array | see https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Situation/pkg/Enumerations/enum/TrafficTypeEnum
SituationRecord | obstructionType, reroutingManagementType, constructionWorkType, generalInstructionToRoadUsersType, roadOrCarriagewayOrLaneManagementType, ...                                  | situationRecordSubtype
SituationRecord | actionPlanIdentifier              | actionPlanIdentifier | VARCHAR ||
SituationRecord | operatorActionStatus              | operatorActionStatus | VARCHAR | see https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Situation/pkg/Enumerations/enum/OperatorActionStatusEnum|
SituationRecord | roadworksDurationClassification   | roadworksDurationClassification | VARCHAR |see https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Situation/pkg/Enumerations/enum/RoadworksDurationEnum|
SituationRecord | mobility/mobilityType             | mobilityType | VARCHAR |see https://datexbrowserv34.tamtamresearch.com/#/enumeration/ns/Situation/pkg/Enumerations/enum/MobilityTypeEnum|
SituationRecord | roadworksExtension/roadworksExtended/roadworksLayout | roadworksLayout | VARCHAR | This is a custom extension declared in  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension. See there for detailed description|
SituationRecord | urlLinkAddress             | urlLink[0].urlLinkAddress | VARCHAR | Though multiple URLs might be provided, we limit to the first
SituationRecord | locationReference/linearExtended/geoJsonGeometry | geometry | Geometry | EPSG4326 (WGS84) geometry
SituationRecord | locationReference/linearWithinLinearElement/linearElement/roadName | roadName | VARCHAR | 
SituationRecord | locationReference/linearWithinLinearElement/linearElement/roadNumber | roadNumber | VARCHAR | 
SituationRecord | locationReference.linearWithinLinearElement.fromPoint.fromReferent.referentIdentifier | fromASBSegmentFromNode| VARCHAR | 
SituationRecord | locationReference.linearWithinLinearElement.fromPoint.towardsReferent.referentIdentifier| fromASBSegmentTowardsNode | VARCHAR |
SituationRecord | locationReference.linearWithinLinearElement.fromPoint.distanceAlong| fromASBSegmentStation | INT |
SituationRecord | locationReference.linearWithinLinearElement.toPoint.fromReferent.referentIdentifier| toASBSegmentFromNode | VARCHAR |
SituationRecord | locationReference.linearWithinLinearElement.toPoint.towardsReferent.referentIdentifier| toASBSegmentTowardsNode | VARCHAR |
SituationRecord | locationReference.linearWithinLinearElement.toPoint.distanceAlong| toASBSegmentStation | INT |
SituationRecord | locationReference.supplementaryPositionalDescription.lengthAffected| lengthAffected  DOUBLE |
SituationRecord | temporarySpeedLimit ?? operatorActionExtension.operatorActionExtended.mainSpeedLimit| temporarySpeedLimit | INT | Note: Traffic Events usually use SpeedManagementAction with property `temporarySpeedLimit` to communicate speedlimits.  German [Datenmodell für Baustellen Version 04-00-00 – 05|2017](https://mobilithek.info/cms/downloads/dataprofile-roadworks) profile extension introduced operatorActionExtended.mainSpeedLimit and minSpeedLimit instead. We unify the naming here and only consider mainSpeedLimit
