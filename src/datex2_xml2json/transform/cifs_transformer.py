import copy
import json
import logging
from collections import defaultdict
from datetime import date, datetime

from datex2_xml2json.util import JsonDict

from .jsonata_transformer import JsonataTransformer
from .validity_period_converter import LOCAL_TIMEZONE, convert_periods, has_ended_before

logger = logging.getLogger(__name__)

# TODO: PublicEvent notificcations and GeneralInstructionOrMessageToRoadUsers do not really match
# TODO how can we deduce direction for NRW incidents
cifs_expression = """
{
    "incidents": features[
        properties.type!="CarParks" and
        properties.type!="ReroutingManagement" and
        properties.type!="EquipmentOrSystemFault" and
        properties.validityStatus!="suspended"
        ][].{
        "id": properties.id,
        /* cause will be popped during post-processing. We use it to merge situation records with their cause */
        "cause": properties.cause,
        "creationtime": properties.situationRecordCreationTime,
        "updatetime": properties.situationRecordVersionTime,
        "source": properties.sourceIdentification? {
            "reference": properties.sourceIdentification
        },
        "description": properties.roadworksName ? properties.roadworksName : properties.description ?? "-",
        "starttime": properties.overallStartTime,
        "endtime": properties.overallEndTime,
        /* validPeriods and exceptionPeriods are converted into a CIFS schedule in post_transform */
        "validPeriods": properties.validPeriods,
        "exceptionPeriods": properties.exceptionPeriods,
        "direction": "ONE_DIRECTION",
        "street": $trim(properties.roadNumber?($contains(properties.roadName, properties.roadNumber)?
          properties.roadName: properties.roadNumber & " " & properties.roadName): $split(properties.description, "\n")[0] ??
          "Unbekannte Straße"),
        "type": (
            $typeBySubtypeLookup := {
                "carriagewayClosures": "ROAD_CLOSED",
                "closedPermanentlyForTheWinter": "ROAD_CLOSED",
                "overnightClosures": "ROAD_CLOSED",
                "roadClosed": "ROAD_CLOSED",
                "unprotectedAccidentArea": "ACCIDENT"
                };
            $typeLookup := {
                "Accident": "ACCIDENT",
                "AnimalPresence": "HAZARD",
                "AnimalPresenceObstruction": "HAZARD",
                "AbnormalTraffic": "JAM",
                "AuthorityOperation": "HAZARD",
                "Conditions": "HAZARD",
                "ConstructionWorks": "CONSTRUCTION",
                "EnvironmentalObstruction": "HAZARD",
                "GeneralObstruction": "HAZARD",
                "GeneralNetworkManagement": "HAZARD",
                "InfrastructureDamageObstruction": "HAZARD",
                "MaintenanceWorks": "CONSTRUCTION",
                "Obstruction": "HAZARD",
                "RoadOrCarriagewayOrLaneManagement":"HAZARD",
                "SpeedManagement": "HAZARD",
                "VehicleObstruction": "HAZARD",
                "PublicEvent": "CHIT_CHAT",
                "GeneralInstructionOrMessageToRoadUsers": "CHIT_CHAT",
                "NonWeatherRelatedRoadConditions": "HAZARD",
                "WeatherRelatedRoadConditions": "HAZARD",
                "DisturbanceActivity": "CHIT_CHAT",
                "TransitInformation": "CHIT_CHAT"
                };
            $lookup($typeBySubtypeLookup , properties.situationRecordSubtype)?:$lookup($typeLookup , properties.type)?:"HAZARD"),
        "subtype": (
            $subtypeByTypeLookup := {
                /* Accident (no subtypes, as DATEXII does not provide accident severity) */
                /* AnimalPresence has no exact correspondance, we prefer HAZARD_ON_SHOULDER_ANIMALS over HAZARD_ON_ROAD_ROAD_KILL */
                "AnimalPresence": "HAZARD_ON_SHOULDER_ANIMALS",
                "AnimalPresenceObstruction": "HAZARD_ON_SHOULDER_ANIMALS",
                "AuthorityOperation": "HAZARD_ON_ROAD",
                "GeneralNetworkManagement": "HAZARD_ON_ROAD",
                "InfrastructureDamageObstruction": "HAZARD_ON_ROAD",
                "MaintenanceWorks": "HAZARD_ON_ROAD_CONSTRUCTION",
                "Obstruction": "HAZARD_ON_ROAD",
                "RoadOrCarriagewayOrLaneManagement": "HAZARD_ON_ROAD",
                "VehicleObstruction": "HAZARD_ON_ROAD",
                "WeatherRelatedRoadConditions": "HAZARD_WEATHER"
                };
            $subtypeBySubtypeLookup := {
                /* AbnormalTraffic (no subtype for unspecifiedAbnormalTraffic and other)*/
                "stationaryTraffic": "JAM_STAND_STILL_TRAFFIC",
                "queuingTraffic": "JAM_HEAVY_TRAFFIC",
                "slowTraffic": "JAM_MODERATE_TRAFFIC",
                "heavyTraffic": "JAM_LIGHT_TRAFFIC",
                /* Accident (no subtypes, as DATEXII does not provide accident severity) */
                "roadworks": "HAZARD_ON_ROAD_CONSTRUCTION",
                /* EnvironmentalObstruction*/
                "avalanches": "HAZARD_WEATHER",
                "earthquakeDamage": "HAZARD_ON_ROAD",
                "fallenTrees": "HAZARD_ON_ROAD_OBJECT",
                "fallingIce": "HAZARD_WEATHER_HAIL",
                "fallingLightIceOrSnow": "HAZARD_WEATHER_FREEZING_RAIN",
                "flashFloods": "HAZARD_WEATHER_MONSOON",
                "flooding": "HAZARD_WEATHER_FLOOD",
                "forestFire": "HAZARD_WEATHER",
                "grassFire": "HAZARD_WEATHER",
                "landslips": "HAZARD_ON_ROAD",
                "mudSlide": "HAZARD_ON_ROAD",
                "sewerOverflow": "HAZARD_ON_ROAD",
                "rockfalls": "HAZARD_ON_ROAD",
                "seriousFire": "HAZARD_WEATHER",
                "smokeOrFumes": "HAZARD_WEATHER",
                "stormDamage": "HAZARD_ON_ROAD",
                "subsidence": "HAZARD_ON_ROAD",
                /* GeneralNetworkManagement (default defined via subtypeByTypeLookup, no exceptions )*/
                /* Obstruction (default defined via subtypeByTypeLookup, here only exceptions ) */
                "objectOnTheRoad": "HAZARD_ON_ROAD_OBJECT",
                "objectsFallingFromMovingVehicle": "HAZARD_ON_ROAD_OBJECT",
                "obstructionOnTheRoad": "HAZARD_ON_ROAD_OBJECT",
                /* RoadOrCarriagewayOrLaneManagement (default defined via subtypeByTypeLookup, here only exceptions ) */
                "carriagewayClosures": "ROAD_CLOSED_CONSTRUCTION",/* TODO: subtype needs to be figured out via sibling situationRecord*/
                "closedPermanentlyForTheWinter": "ROAD_CLOSED_HAZARD",
                "doNotUseSpecifiedLanesOrCarriageways": "HAZARD_ON_ROAD_LANE_CLOSED",
                "laneClosures": "HAZARD_ON_ROAD_LANE_CLOSED",
                "overnightClosures": "ROAD_CLOSED_CONSTRUCTION",/* TODO: subtype needs to be figured out via sibling situationRecord*/
                "roadClosed": "ROAD_CLOSED_CONSTRUCTION", /* TODO: subtype needs to be figured out via sibling situationRecord*/
                /* VehicleObstruction (default defined via subtypeByTypeLookup, here only exceptions )*/
                "abandonedVehicle": "HAZARD_ON_ROAD_CAR_STOPPED",
                "brokenDownBus": "HAZARD_ON_ROAD_CAR_STOPPED",
                "brokenDownHeavyLorry": "HAZARD_ON_ROAD_CAR_STOPPED",
                "brokenDownVehicle": "HAZARD_ON_ROAD_CAR_STOPPED",
                "damagedVehicle": "HAZARD_ON_ROAD_CAR_STOPPED",
                "emergencyVehicle": "HAZARD_ON_ROAD_EMERGENCY_VEHICLE",
                "unlitVehicleOnTheRoad": "HAZARD_ON_ROAD_CAR_STOPPED",
                "vehicleOnFire": "HAZARD_ON_ROAD_CAR_STOPPED",
                /* NonWeatherRelatedRoadConditions */
                "roadSurfaceInPoorCondition": "HAZARD_ON_ROAD_POT_HOLE"
                };
            $lookup($subtypeBySubtypeLookup, properties.situationRecordSubtype)?:$lookup($subtypeByTypeLookup, properties.type)
        ),
        /* Note: As geometries might be LineStrings, Points or even MultiLineStrings, we just copy them and
           handle them in a post_transform. Note: For Points, a zero-length polyline linestring will be created,
           multilines will result in multiple CIFS events. */
        "geometry": geometry
    } ?? []
}
"""

# In case multiple incidents describe the same situation, usually because of an caused/effect relation,
# we pick the incident, whose type/subtype are ranked highest (most informative/important)
DEFAULT_INCIDENT_PRIORITY = 1
TYPE_PRIORITIES = {'ROAD_CLOSED': 10, 'ACCIDENT': 9, 'JAM': 8, 'HAZARD': 7, 'POLICE': 2, 'CHIT_CHAT': 1}
SUBTYPE_PRIORITIES = {'ROAD_CLOSED': 10, 'ACCIDENT': 9, 'JAM': 8, 'HAZARD': 7, 'POLICE': 2, 'CHIT_CHAT': 1}

# Properties which may differ between two incidents describing the same situation in opposite directions
PROPERTIES_IGNORED_FOR_OPPOSITE_DIRECTION_MERGE = {'id', 'polyline', 'direction', 'creationtime', 'updatetime'}


class CifsTransformer(JsonataTransformer):
    def __init__(self, ended_before: date | None = None) -> None:
        """
        ended_before: incidents ending before this date (in LOCAL_TIMEZONE) are omitted. Defaults to the
        current date at transformation time.
        """

        super().__init__(cifs_expression)
        self.ended_before = ended_before

    def _group_incidents_by_cause(self, incidents: list[JsonDict]) -> dict[str, list[JsonDict]]:
        grouped_incidents: dict[str, list[JsonDict]] = defaultdict(list)

        for incident in incidents:
            cause_or_incident_id = incident.pop('cause', incident['id'])
            grouped_incidents[cause_or_incident_id].append(incident)

        return grouped_incidents

    def _get_type_sub_type_prio(self, incident: JsonDict) -> int:
        return max(
            TYPE_PRIORITIES.get(str(incident.get('type')), DEFAULT_INCIDENT_PRIORITY),
            SUBTYPE_PRIORITIES.get(str(incident.get('subtype')), DEFAULT_INCIDENT_PRIORITY),
        )

    def _merge_incident_group(self, incident_group: list[JsonDict]) -> JsonDict:
        # Assumptions: besides type and subtype, all properties are assumed to be equals
        # (TODO: we might check this explicitly)
        #
        # For now, all incidents are merged into one single incident which should represent all of them.
        # Rules are as follows:
        # * highest priority subtype/type wins
        # TODO: subtype for road_closed to be set according to other incidents
        # TODO: should jam be communicated in addition?
        if not incident_group:
            raise ValueError('incident_group must not be empty')

        highest_prio = None
        highest_prio_type = None
        highest_prio_subtype = None
        highest_prio_incident: JsonDict = incident_group[0]

        for incident in incident_group:
            current_prio = self._get_type_sub_type_prio(incident)
            if highest_prio is None or current_prio > highest_prio:
                logger.debug(
                    f'For {incident["id"]}, replace {highest_prio} {highest_prio_type} {highest_prio_subtype}'
                    f' by {incident.get("type")} {incident.get("subtype")}'
                )
                highest_prio = current_prio
                highest_prio_type = incident.get('type')
                highest_prio_subtype = incident.get('subtype')
                highest_prio_incident = incident
            else:
                logger.debug(
                    f'For {incident["id"]}, do not replace {highest_prio} {highest_prio_type} {highest_prio_subtype}'
                    f' by {incident.get("type")} {incident.get("subtype")}'
                )
        return highest_prio_incident

    def _transform_polyline_geom(self, linestring_coordinates: list[list[float]]) -> str:
        """
        Converts GeoJSON linestring coordinates array into CIFS polyline string.
        The list of lon/lat coords (like [[10.0, 49.0], [11.0, 49.0]]) is converted into a
        lat/lon ordered string ("49.0 10.0 49.0 11.0").
        """
        return ' '.join([f'{coords[1]} {coords[0]}' for coords in linestring_coordinates])

    def _transform_incident_geometry(self, incident: JsonDict) -> list[JsonDict]:
        """
        Converts GeoJSON geometry of incident into a CIFS polyline.
        As the GeoJSON geometry might be a MultiLineString, we return an array
        of (in case of a multilinestring) multiple CIFS incidents with linear polylines.
        Note: Point geometries will be converted into zero-length linestrings.
        """
        geometry = incident.pop('geometry')
        geometry_type = geometry['type']
        coordinates = geometry['coordinates']

        if geometry_type == 'MultiLineString':
            exploded_incidents = []
            cnt = 0
            for linestring_coordinates in coordinates:
                cloned_incident = copy.deepcopy(incident)
                cloned_incident['id'] = f'{cloned_incident["id"]}.{cnt:02d}'
                cloned_incident['polyline'] = self._transform_polyline_geom(linestring_coordinates)
                exploded_incidents.append(cloned_incident)
                cnt += 1

            return exploded_incidents

        if geometry_type == 'Point':
            incident['polyline'] = f'{coordinates[1]} {coordinates[0]}'
        elif geometry_type == 'LineString':
            incident['polyline'] = self._transform_polyline_geom(coordinates)
        else:
            logger.error('Unexpected geometry type %s for incident %s, incident is omitted', geometry_type, incident.get('id'))
            return []

        return [incident]

    def _split_incident_by_validity(self, incident: JsonDict) -> list[JsonDict]:
        """
        Converts validPeriods and exceptionPeriods of incident into a CIFS schedule.
        As a CIFS schedule can only describe one weekly pattern, an incident whose periods apply different times of
        day to the same weekday is split into multiple incidents with consecutive validities. Their ids are
        suffixed by .v01, .v02, ...
        An incident whose periods are never active is omitted.
        """
        validities = convert_periods(
            incident.get('starttime'),
            incident.get('endtime'),
            incident.pop('validPeriods', None),
            incident.pop('exceptionPeriods', None),
        )
        if not validities:
            logger.info('Omitted incident %s, as its validity periods are never active', incident.get('id'))
            return []
        if len(validities) == 1:
            # starttime/endtime are only set if derived from periods, i.e. in case overall times are missing
            incident.update({key: value for key, value in validities[0].items() if value is not None})
            return [incident]

        split_incidents = []
        for cnt, validity in enumerate(validities, start=1):
            split_incident = copy.deepcopy(incident)
            split_incident.update(validity)
            split_incident['id'] = f'{incident["id"]}.v{cnt:02d}'
            split_incidents.append(split_incident)
        return split_incidents

    @staticmethod
    def _check_timestamps(incident: JsonDict) -> None:
        """Raises ValueError if a timestamp of incident is not a valid ISO 8601 datetime, as an invalid timestamp
        would invalidate the whole CIFS feed."""
        for key in ('creationtime', 'updatetime', 'starttime', 'endtime'):
            value = incident.get(key)
            if value is not None:
                try:
                    datetime.fromisoformat(value)
                except (TypeError, ValueError) as e:
                    raise ValueError(f'Invalid {key} {value!r}') from e

    def _split_incidents_by_validity_and_filter_outdated(self, incidents: list[JsonDict]) -> list[JsonDict]:
        ended_before = self.ended_before or datetime.now(tz=LOCAL_TIMEZONE).date()

        current_incidents = []
        ommited_cnt = 0
        for incident in incidents:
            try:
                self._check_timestamps(incident)
                for split_incident in self._split_incident_by_validity(incident):
                    if not has_ended_before(split_incident.get('endtime'), ended_before):
                        current_incidents.append(split_incident)
                    else:
                        ommited_cnt += 1
            except Exception:
                logger.exception('Error while splitting incident %s', incident.get('id'))

        if ommited_cnt > 0:
            logger.info('Omitted %d incidents which ended before %s', ommited_cnt, ended_before)

        return current_incidents

    def _merge_grouped_incidents_and_handle_geometry(self, grouped_incidents: dict[str, list[JsonDict]]) -> list[JsonDict]:
        incidents = []
        for key in grouped_incidents:
            try:
                incident = self._merge_incident_group(grouped_incidents[key])
                incidents.extend(self._transform_incident_geometry(incident))
            except Exception:
                logger.exception('Error while merging for incidents of key %s, skipping all of them', key)

        return incidents

    @staticmethod
    def _reversed_polyline(polyline: str) -> str:
        coordinates = polyline.split(' ')
        pairs = [coordinates[i : i + 2] for i in range(0, len(coordinates), 2)]
        return ' '.join(coordinate for pair in reversed(pairs) for coordinate in pair)

    @staticmethod
    def _opposite_direction_key(incident: JsonDict) -> str:
        return json.dumps(
            {key: value for key, value in incident.items() if key not in PROPERTIES_IGNORED_FOR_OPPOSITE_DIRECTION_MERGE},
            sort_keys=True,
        )

    def _merge_opposite_directions(self, incidents: list[JsonDict]) -> list[JsonDict]:
        """
        Merges pairs of incidents which are identical, except for id, creation/update time and a polyline in
        reverse order, into a single incident with direction BOTH_DIRECTIONS. The merged incident retains the id of
        the first one, the earliest creationtime and the latest updatetime.
        Single-coordinate polylines are never merged, as their direction cannot be derived.
        """
        unmatched: dict[tuple[str, str], JsonDict] = {}
        merged = []
        for incident in incidents:
            try:
                polyline = incident.get('polyline')
                if not polyline or incident.get('direction') != 'ONE_DIRECTION':
                    merged.append(incident)
                    continue
                key = self._opposite_direction_key(incident)
                reversed_polyline = self._reversed_polyline(polyline)
                opposite = unmatched.pop((key, reversed_polyline), None) if reversed_polyline != polyline else None
                if opposite is None:
                    unmatched[(key, polyline)] = incident
                    merged.append(incident)
                    continue

                logger.debug('Merge %s and %s with opposite directions', opposite['id'], incident['id'])
                opposite['direction'] = 'BOTH_DIRECTIONS'
                for time_key, pick in (('creationtime', min), ('updatetime', max)):
                    times = [t for t in (opposite.get(time_key), incident.get(time_key)) if t]
                    if times:
                        opposite[time_key] = pick(times, key=self._comparable_time)
            except Exception:
                logger.exception('Error while merging opposite directions for incident %s, skipping it', incident.get('id'))
        return merged

    @staticmethod
    def _comparable_time(iso_datetime_string: str) -> datetime:
        """Returns an offset-aware datetime, interpreting a datetime without offset as LOCAL_TIMEZONE time."""
        value = datetime.fromisoformat(iso_datetime_string)
        return value if value.tzinfo else value.replace(tzinfo=LOCAL_TIMEZONE)

    def post_transform(self, a_dict: JsonDict) -> JsonDict:
        """
        Merges incidents with their causing incident, and split incidents with MultiLineGeoms
        in an incident per LineString.
        Afterwards, validPeriods and exceptionPeriods of each retained incident are converted into CIFS schedules,
        which may split it into multiple incidents. Incidents which ended before ended_before are omitted.
        Finally, incidents which only differ by a reversed polyline are merged into one with direction BOTH_DIRECTIONS.
        """
        grouped_incidents = self._group_incidents_by_cause(a_dict['incidents'])
        incidents = self._merge_grouped_incidents_and_handle_geometry(grouped_incidents)
        current_incidents = self._split_incidents_by_validity_and_filter_outdated(incidents)
        a_dict['incidents'] = self._merge_opposite_directions(current_incidents)
        return a_dict
