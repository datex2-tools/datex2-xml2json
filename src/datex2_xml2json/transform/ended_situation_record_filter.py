import logging
from datetime import date

from datex2_xml2json.util import JsonDict

from .base import AbstractTransformer
from .validity_period_converter import has_ended_before

logger = logging.getLogger(__name__)


class EndedSituationRecordFilter(AbstractTransformer):
    """
    Removes situation records of a DATEX II 2.2 publication (as loaded from XML) whose
    validity/validityTimeSpecification/overallEndTime is before ended_before.
    Situations without remaining situation records are removed as well.
    """

    def __init__(self, ended_before: date) -> None:
        self.ended_before = ended_before

    def _has_ended(self, situation_record: JsonDict) -> bool:
        """Returns True if situation_record has ended before ended_before. A situation record with an invalid
        overallEndTime is treated as ended, i.e. dropped, as it could not be converted anyway."""
        end = situation_record.get('validity', {}).get('validityTimeSpecification', {}).get('overallEndTime')
        try:
            return has_ended_before(end, self.ended_before)
        except (TypeError, ValueError):
            logger.warning('Omitted situation record %s with invalid overallEndTime %r', situation_record.get('id'), end)
            return True

    def transform(self, publication: JsonDict) -> JsonDict:
        payload = publication.get('d2LogicalModel', {}).get('payloadPublication', {})
        if 'situation' not in payload:
            return publication

        omitted = 0
        situations = []
        for situation in payload['situation']:
            situation_records = situation.get('situationRecord', [])
            retained = [record for record in situation_records if not self._has_ended(record)]
            omitted += len(situation_records) - len(retained)
            if retained:
                situation['situationRecord'] = retained
                situations.append(situation)
        payload['situation'] = situations

        if omitted:
            logger.info('Omitted %d situation records which ended before %s', omitted, self.ended_before)
        return publication
