from typing import Any

import pytest

from datex2_xml2json.transform import Cifs2GeoJSONTransformer


def test_polyline_is_converted_to_lon_lat_linestring() -> None:
    cifs = {'incidents': [{'id': 'a.1', 'type': 'ROAD_CLOSED', 'polyline': '47.606249 8.110721 47.60628 8.110684'}]}

    actual = Cifs2GeoJSONTransformer().transform(cifs)

    assert actual == {
        'type': 'FeatureCollection',
        'features': [
            {
                'type': 'Feature',
                'properties': {'id': 'a.1', 'type': 'ROAD_CLOSED'},
                'geometry': {'type': 'LineString', 'coordinates': [[8.110721, 47.606249], [8.110684, 47.60628]]},
            }
        ],
    }


def test_single_coordinate_polyline_is_converted_to_point() -> None:
    cifs = {'incidents': [{'id': 'a.1', 'polyline': '47.606249 8.110721'}]}

    actual = Cifs2GeoJSONTransformer().transform(cifs)

    assert actual['features'][0]['geometry'] == {'type': 'Point', 'coordinates': [8.110721, 47.606249]}


def test_missing_or_malformed_polyline_results_in_null_geometry() -> None:
    cifs = {'incidents': [{'id': 'a.1'}, {'id': 'b.1', 'polyline': '47.6 8.1 47.7'}, {'id': 'c.1', 'polyline': '47.6 x'}]}

    actual = Cifs2GeoJSONTransformer().transform(cifs)

    assert [feature['geometry'] for feature in actual['features']] == [None, None, None]


@pytest.mark.parametrize(
    ('schedule', 'opening_hours'),
    [
        (
            {
                'monday': '07:00-19:00',
                'tuesday': '07:00-19:00',
                'wednesday': '07:00-19:00',
                'thursday': '07:00-19:00',
                'friday': '07:00-19:00',
            },
            'Mo-Fr 07:00-19:00',
        ),
        ({'monday': '08:00-17:00', 'tuesday': '08:00-17:00', 'friday': '08:00-17:00'}, 'Mo,Tu,Fr 08:00-17:00'),
        ({'everyday': '00:00-06:00,19:00-23:59'}, 'Mo-Su 19:00-06:00'),
        ({'everyday': '00:00-23:59'}, '24/7'),
        (
            {
                'monday': '20:00-23:59',
                'tuesday': '00:00-05:00,20:00-23:59',
                'wednesday': '00:00-05:00,20:00-23:59',
                'thursday': '00:00-05:00,20:00-23:59',
                'friday': '00:00-05:00',
            },
            'Mo-Th 20:00-05:00',
        ),
        ({'saturday': '08:00-12:00', 'monday': '07:00-19:00', 'sunday': '08:00-12:00'}, 'Mo 07:00-19:00, Sa,Su 08:00-12:00'),
        # sunday is followed by monday
        ({'sunday': '22:00-23:59', 'monday': '00:00-04:00,08:00-12:00'}, 'Mo 08:00-12:00, Su 22:00-04:00'),
        # range ending at midnight without a range starting at midnight on the next day
        ({'friday': '20:00-23:59', 'saturday': '08:00-12:00'}, 'Fr 20:00-24:00, Sa 08:00-12:00'),
        # whole days are not joined
        ({'monday': '00:00-23:59', 'tuesday': '00:00-23:59', 'wednesday': '00:00-05:00'}, 'Mo,Tu 00:00-24:00, We 00:00-05:00'),
        # range of the previous day extending past midnight is not overridden by the next day's rule
        ({'monday': '20:00-23:59', 'tuesday': '00:00-05:00,08:00-12:00'}, 'Mo 20:00-05:00, Tu 08:00-12:00'),
        # joined ranges with equal start and end would be ambiguous
        ({'monday': '05:00-23:59', 'tuesday': '00:00-05:00'}, 'Mo 05:00-24:00, Tu 00:00-05:00'),
        # joined ranges ending after their start would be read as same day ranges and lose 24 hours
        ({'monday': '20:00-23:59', 'tuesday': '00:00-22:00'}, 'Mo 20:00-24:00, Tu 00:00-22:00'),
        (
            {
                'monday': '07:00-23:59',
                'tuesday': '00:00-18:00,18:15-23:59',
                'wednesday': '00:00-18:00',
                'thursday': '07:00-18:00',
                'friday': '07:00-18:00',
            },
            'Mo 07:00-24:00, Tu 00:00-18:00,18:15-18:00, Th,Fr 07:00-18:00',
        ),
    ],
)
def test_schedule_is_converted_to_osm_opening_hours(schedule: dict[str, str], opening_hours: str) -> None:
    cifs = {'incidents': [{'id': 'a.1', 'schedule': schedule, 'polyline': '47.6 8.1 47.7 8.2'}]}

    actual = Cifs2GeoJSONTransformer().transform(cifs)

    assert actual['features'][0]['properties']['schedule'] == opening_hours


def test_empty_feed_results_in_feature_collection_without_features() -> None:
    assert Cifs2GeoJSONTransformer().transform({'incidents': []}) == {'type': 'FeatureCollection', 'features': []}


@pytest.mark.parametrize('polyline', ['   ', '47.6 nan 47.7 8.2', '47.6 inf'])
def test_empty_or_non_finite_polyline_results_in_null_geometry(polyline: str) -> None:
    actual = Cifs2GeoJSONTransformer().transform({'incidents': [{'id': 'a.1', 'polyline': polyline}]})

    assert actual['features'][0]['geometry'] is None


@pytest.mark.parametrize('schedule', [{'monday': ''}, {'monday': '07:00'}, {'monday': 7}])
def test_malformed_schedule_results_in_null_schedule(schedule: dict[str, Any]) -> None:
    cifs = {
        'incidents': [
            {'id': 'a.1', 'schedule': schedule, 'polyline': '47.6 8.1 47.7 8.2'},
            {'id': 'b.1', 'schedule': {'monday': '07:00-19:00'}, 'polyline': '47.6 8.1 47.7 8.2'},
        ]
    }

    actual = Cifs2GeoJSONTransformer().transform(cifs)

    assert [feature['properties']['schedule'] for feature in actual['features']] == [None, 'Mo 07:00-19:00']
