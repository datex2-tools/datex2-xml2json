from pathlib import Path

import pytest

from datex2_xml2json.util import atomic_write


def _files_in(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir())


def test_content_is_written_to_path_and_missing_directories_are_created(tmp_path: Path) -> None:
    target = tmp_path / 'out' / 'result.json'

    with atomic_write(target) as f:
        f.write('{"ä": 1}')

    assert target.read_text(encoding='utf-8') == '{"ä": 1}'
    assert _files_in(target.parent) == ['result.json']


def test_path_is_not_replaced_before_with_block_completed(tmp_path: Path) -> None:
    target = tmp_path / 'result.json'
    target.write_text('old')

    with atomic_write(target) as f:
        f.write('new')
        f.flush()
        assert target.read_text() == 'old'

    assert target.read_text() == 'new'


def test_failure_leaves_path_unchanged_and_removes_temporary_file(tmp_path: Path) -> None:
    target = tmp_path / 'result.json'
    target.write_text('old')

    with pytest.raises(RuntimeError, match='failed'):
        with atomic_write(target) as f:
            f.write('partial')
            raise RuntimeError('failed')

    assert target.read_text() == 'old'
    assert _files_in(tmp_path) == ['result.json']


def test_result_has_usual_permissions(tmp_path: Path) -> None:
    target = tmp_path / 'result.json'

    with atomic_write(target) as f:
        f.write('{}')

    # temporary files are created owner-only (0o600), the result should be readable for group and others
    assert target.stat().st_mode & 0o044 == 0o044
