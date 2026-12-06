# Changelog

The changelog lists most feature changes between each release. Search GitHub issues and pull requests for smaller issues.

## Upcoming
- geojson/geoparquet: added fields `overallSituationRoadworksName`, `overallSituationValidityStatus`,`overallSituationStartTime`, `overallSituationEndTime` which are extracted from the German MDM Baustellen-Profil-4-00-00 `situationExtension.situationExtended.overallSitation`, if available. Note: these may be null, if the original publication does not provide this extension.
- geojson/geoparquet: field `routeRecommendation` of type `string` changed to `routeRecommendation` of type array of `string`s.


## 0.0.4
- first release published via pypi

## 0.0.1
- Initial release
