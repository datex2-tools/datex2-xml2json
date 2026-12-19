# Changelog

The changelog lists most feature changes between each release. Search GitHub issues and pull requests for smaller issues.

## Unreleased
-

## 0.0.6
- fix: `originalNumberOfLanes` was silently dropped and is now moved to `supplementaryPositionalDescription/carriageway[0]/originalNumberOfLanes`. This also fixes GeoJSON/GeoParquet output, which had `originalNumberOfLanes` unset for every situation record. Note: No validation/sanitizing is performed for the number of lanes. Some publications report implausible numbers like e.g. `0` or `80`.
- New output format `cifs_geojson` transforms `CIFS` output into a GeoJSON file. `source.reference` becomes `reference` and the `schedule` property is converted into an OSM OpeningHours string.
- Support for merging of json files via `datex2_xml2json.merge.merge_json_files`
- fix: corrected `cifs_schema.json` meta-schema URI to `https://json-schema.org/draft/2020-12/schema`
- fix: missing `exceptionPeriods` have been added to flat GeoJSON / GeoParquet output
- New option `-e`/`--filter_ended_before YYYY-MM-DD` removes ended situation records before that date from all output formats. Situation records with an invalid `overallEndTime` are dropped.
- CIFS:
  - fix: Situation records are now grouped into one CIFS incident by their DATEX II `cause` and no longer by brittle situation record id patterns. The highest priority type/subtype of a group wins.
  - `validPeriods` and `exceptionPeriods` are converted into a CIFS `schedule` (e.g. `{"monday": "05:00-22:00"}`). Recurring periods are clipped to the overall start/end time, and periods without an end are supported. A CIFS schedule can only describe one weekly pattern. So an incident whose periods use different times of day on the same weekday is split into consecutive incidents whose ids get the suffixes `.v01`, `.v02`, …
  - Incidents which differ only in a reversed polyline are merged into one incident with direction `BOTH_DIRECTIONS`.
  - `sourceIdentification` is provided as `source.reference`.
  - Incidents which ended before today are omitted.
  - Incidents with invalid timestamps are skipped with an error log, so they no longer make the whole feed invalid.
  - `cifs_schema.json`: added missing properties and descriptions, and corrected the meta-schema URI to `https://json-schema.org/draft/2020-12/schema`.
- New output format `cifs_geojson` transforms `CIFS` output into a GeoJSON file. `source.reference` becomes `reference` and the `schedule` property is converted into an OSM OpeningHours string.

## 0.0.5
- geojson/geoparquet: added fields `overallSituationRoadworksName`, `overallSituationValidityStatus`,`overallSituationStartTime`, `overallSituationEndTime` which are extracted from the German MDM Baustellen-Profil-4-00-00 `situationExtension.situationExtended.overallSitation`, if available. Note: these may be null, if the original publication does not provide this extension.
- geojson/geoparquet: field `routeRecommendation` of type `string` changed to `routeRecommendation` of type array of `string`s.

## 0.0.4
- first release published via pypi

## 0.0.1
- Initial release
