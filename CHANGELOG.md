# Changelog

The changelog lists most feature changes between each release. Search GitHub issues and pull requests for smaller issues.

## Unreleased
- fix: `originalNumberOfLanes` was silently dropped and is now moved to `supplementaryPositionalDescription/carriageway[0]/originalNumberOfLanes`. This also fixes GeoJSON/GeoParquet output, which had `originalNumberOfLanes` unset for every situation record. Note: No validation/sanitizing is performed for the number of lanes. Some publications report implausible numbers like e.g. `0` or `80`.
- New output format `cifs_geojson` transforms `CIFS` output into a GeoJSON file. `source.reference` becomes `reference` and the `schedule` property is converted into an OSM OpeningHours string.
- Support for merging of json files via `datex2_xml2json.merge.merge_json_files`
- fix: corrected `cifs_schema.json` meta-schema URI to `https://json-schema.org/draft/2020-12/schema`
- fix: missing `exceptionPeriods` have been added to flat GeoJSON / GeoParquet output

## 0.0.5
- geojson/geoparquet: added fields `overallSituationRoadworksName`, `overallSituationValidityStatus`,`overallSituationStartTime`, `overallSituationEndTime` which are extracted from the German MDM Baustellen-Profil-4-00-00 `situationExtension.situationExtended.overallSitation`, if available. Note: these may be null, if the original publication does not provide this extension.
- geojson/geoparquet: field `routeRecommendation` of type `string` changed to `routeRecommendation` of type array of `string`s.

## 0.0.4
- first release published via pypi

## 0.0.1
- Initial release
