from datetime import date
from typing import Any

from datex2_xml2json.transform import EndedSituationRecordFilter


def _record(record_id: str, end: str | None) -> dict[str, Any]:
    validity_time_specification = {'overallStartTime': '2026-12-01T00:00:00+01:00'}
    if end:
        validity_time_specification['overallEndTime'] = end
    return {'id': record_id, 'validity': {'validityTimeSpecification': validity_time_specification}}


def test_ended_situation_records_and_empty_situations_are_removed() -> None:
    publication = {
        'd2LogicalModel': {
            'payloadPublication': {
                'situation': [
                    {
                        'id': 's1',
                        'situationRecord': [_record('r1', '2026-12-10T23:59:00+01:00'), _record('r2', '2026-12-11T00:00:00+01:00')],
                    },
                    {'id': 's2', 'situationRecord': [_record('r3', '2026-12-10T22:59:00Z')]},
                    {'id': 's3', 'situationRecord': [_record('r4', None)]},
                ]
            }
        }
    }

    result = EndedSituationRecordFilter(date(2026, 12, 11)).transform(publication)

    situations = result['d2LogicalModel']['payloadPublication']['situation']
    assert [(s['id'], [r['id'] for r in s['situationRecord']]) for s in situations] == [('s1', ['r2']), ('s3', ['r4'])]


def test_publication_without_situations_is_unchanged() -> None:
    publication: dict[str, Any] = {'d2LogicalModel': {'payloadPublication': {}}}

    assert EndedSituationRecordFilter(date(2026, 12, 11)).transform(publication) == publication


def test_situation_record_with_invalid_end_is_removed_only() -> None:
    publication = {
        'd2LogicalModel': {
            'payloadPublication': {
                'situation': [
                    {'id': 's1', 'situationRecord': [_record('r1', 'garbage'), _record('r2', '2026-12-12T00:00:00+01:00')]},
                    {'id': 's2', 'situationRecord': [_record('r3', '2026-12-31T24:00:00Z')]},
                    {'id': 's3', 'situationRecord': [_record('r4', '2026-12-12T00:00:00+01:00')]},
                ]
            }
        }
    }

    result = EndedSituationRecordFilter(date(2026, 12, 11)).transform(publication)

    situations = result['d2LogicalModel']['payloadPublication']['situation']
    assert [(s['id'], [r['id'] for r in s['situationRecord']]) for s in situations] == [('s1', ['r2']), ('s3', ['r4'])]
