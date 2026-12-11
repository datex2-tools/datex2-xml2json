import logging
import math

from datex2_xml2json.util import JsonDict

from .jsonata_transformer import JsonataTransformer

logger = logging.getLogger(__name__)

CIFS_WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
OSM_WEEKDAYS = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']

jsonata_expression = """
{
    "type": "FeatureCollection",
    "features": incidents[].{
        "type": "Feature",
        "properties": {
            "id": id,
            "creationtime": creationtime,
            "updatetime": updatetime,
            "description": description,
            "starttime": starttime,
            "endtime": endtime,
            "direction": direction,
            "street": street,
            "type": type,
            "subtype": subtype,
            "reference": source.reference,
            "schedule": schedule
        },
        /* will be converted to Geometry in post_transform */
        "polyline": polyline
    } ?? []
}
"""


class Cifs2GeoJSONTransformer(JsonataTransformer):
    def __init__(self) -> None:
        super().__init__(jsonata_expression)

    @staticmethod
    def _to_geometry(polyline: str | None) -> JsonDict | None:
        """
        Converts a CIFS polyline (string with space separated lat/lon pairs, e.g. "49.0 10.0 49.0 11.0") into a
        GeoJSON geometry with lon/lat ordered coordinates. A polyline with a single coordinate pair (as generated
        for point locations) is converted into a Point. Returns None for a missing or malformed polyline.
        """
        if not polyline:
            return None
        try:
            values = [float(value) for value in polyline.split()]
        except ValueError:
            return None
        if not values or len(values) % 2 != 0 or not all(math.isfinite(value) for value in values):
            return None

        coordinates = [[lon, lat] for lat, lon in zip(values[::2], values[1::2], strict=True)]
        if len(coordinates) == 1:
            return {'type': 'Point', 'coordinates': coordinates[0]}
        return {'type': 'LineString', 'coordinates': coordinates}

    @staticmethod
    def _osm_time_range(time_range: str) -> tuple[str, str]:
        """Converts a CIFS time range, where 23:59 denotes the end of the day, into start and end of an OSM time range."""
        start, end = time_range.strip().split('-')
        return start, '24:00' if end == '23:59' else end

    @staticmethod
    def _join_ranges_across_midnight(ranges_per_day: dict[int, list[tuple[str, str]]]) -> None:
        """
        Joins a time range ending at midnight with a time range of the following day starting at midnight, as the
        CIFS schedule splits them, e.g. Mo 20:00-24:00 and Tu 00:00-05:00 become Mo 20:00-05:00.
        The schedule is weekly, so sunday is followed by monday. Ranges are only joined if the joined range ends
        before it starts, as OSM interprets only such a range as extending past midnight (Mo 20:00-24:00 and
        Tu 00:00-22:00 joined to Mo 20:00-22:00 would lose 24 hours). Hence whole days (00:00-24:00) are not joined,
        nor are ranges whose joined start and end would be equal (e.g. 05:00-05:00), as their meaning is ambiguous.
        """
        joins = []
        for day, ranges in ranges_per_day.items():
            next_ranges = ranges_per_day.get((day + 1) % 7, [])
            if ranges and next_ranges and ranges[-1][1] == '24:00' and next_ranges[0][0] == '00:00':
                # time ranges are zero-padded HH:MM, so string comparison is chronological
                if next_ranges[0][1] < ranges[-1][0]:
                    joins.append(day)
        for day in joins:
            next_day = (day + 1) % 7
            ranges_per_day[day][-1] = (ranges_per_day[day][-1][0], ranges_per_day[next_day].pop(0)[1])

    @staticmethod
    def _osm_weekdays(day_indexes: list[int]) -> str:
        """Converts sorted weekday indexes into OSM weekday selectors, e.g. [0, 1, 2, 4, 5] -> 'Mo-We,Fr,Sa'."""
        runs: list[list[int]] = []
        for index in day_indexes:
            if runs and index == runs[-1][-1] + 1:
                runs[-1].append(index)
            else:
                runs.append([index])
        # Runs of up to two days are listed (Sa,Su), longer ones are written as range (Mo-Fr)
        selectors = [
            ','.join(OSM_WEEKDAYS[i] for i in run) if len(run) <= 2 else f'{OSM_WEEKDAYS[run[0]]}-{OSM_WEEKDAYS[run[-1]]}' for run in runs
        ]
        return ','.join(selectors)

    @classmethod
    def _to_opening_hours(cls, schedule: dict[str, str] | None) -> str | None:
        """
        Converts a CIFS schedule (e.g. {'monday': '07:00-19:00', 'tuesday': '07:00-19:00'} or
        {'everyday': '00:00-06:00,19:00-23:59'}) into an OSM opening_hours expression
        (e.g. 'Mo,Tu 07:00-19:00' or 'Mo-Su 19:00-06:00') in its most compact form: time ranges split at midnight
        are joined and weekdays sharing the same time ranges are combined into one rule. Weekdays missing in
        schedule are implicitly closed.
        Rules are joined as additional rules (', '), as a normal rule ('; ') would override the part of a time range
        of the previous day which extends past midnight (e.g. in 'Mo 20:00-05:00; Tu 08:00-12:00', Tu 00:00-05:00
        would be closed). As the rules' weekdays never overlap, additional rules do not change their meaning otherwise.
        Raises ValueError for a malformed schedule.
        """
        if not schedule:
            return None
        if 'everyday' in schedule:
            schedule = dict.fromkeys(CIFS_WEEKDAYS, schedule['everyday'])

        ranges_per_day = {
            index: sorted(cls._osm_time_range(time_range) for time_range in schedule[weekday].split(','))
            for index, weekday in enumerate(CIFS_WEEKDAYS)
            if weekday in schedule
        }
        cls._join_ranges_across_midnight(ranges_per_day)

        days_per_time_ranges: dict[str, list[int]] = {}
        for index, ranges in ranges_per_day.items():
            if ranges:
                time_ranges = ','.join(f'{start}-{end}' for start, end in ranges)
                days_per_time_ranges.setdefault(time_ranges, []).append(index)

        if list(days_per_time_ranges.items()) == [('00:00-24:00', list(range(7)))]:
            return '24/7'
        return ', '.join(f'{cls._osm_weekdays(days)} {time_ranges}' for time_ranges, days in days_per_time_ranges.items())

    def post_transform(self, a_dict: JsonDict) -> JsonDict:
        for feature in a_dict.get('features') or []:
            properties = feature['properties']
            if 'schedule' in properties:
                try:
                    properties['schedule'] = self._to_opening_hours(properties['schedule'])
                except (ValueError, AttributeError, TypeError):
                    logger.warning('Incident %s has a malformed schedule %r', properties.get('id'), properties['schedule'])
                    properties['schedule'] = None
            polyline = feature.pop('polyline', None)
            feature['geometry'] = self._to_geometry(polyline)
            if feature['geometry'] is None:
                logger.warning('Incident %s has no valid polyline %r', feature['properties'].get('id'), polyline)
        return a_dict
