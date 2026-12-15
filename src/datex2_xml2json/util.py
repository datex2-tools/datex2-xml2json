import json
import os
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any, TextIO

from rs_xml2json import convert

JsonDict = dict[str, Any]
ValueTransform = dict[str, Callable[[Any], Any]]


@contextmanager
def schema_path(schema: str) -> Iterator[str]:
    """
    Yields a filesystem path to schema (given relative to the package, e.g. schema/cifs_schema.json).

    The path is only valid inside the with block. If the package is imported from a zip file, the whole
    schema directory is extracted temporarily, as schemas reference sibling files via relative paths.
    """
    with as_file(files('datex2_xml2json').joinpath('schema')) as schema_dir:
        yield str(schema_dir / Path(schema).relative_to('schema'))


def _current_umask() -> int:
    umask = os.umask(0)
    os.umask(umask)
    return umask


@contextmanager
def atomic_write(path: str | Path, encoding: str = 'utf-8') -> Iterator[TextIO]:
    """
    Yields a text file to write the content of path to. The content is written to a temporary file in path's
    directory (created if missing), which replaces path only after the with block completed successfully.
    So readers of path never see a partially written file, and path is left unchanged if writing fails, in which
    case the temporary file is removed. The resulting file gets the usual permissions (0o666 minus umask),
    not the owner-only permissions of temporary files.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # The temporary file must be in the same directory (i.e. on the same file system) to be renamed atomically
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f'.{target.name}.', suffix='.tmp')
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, 'w', encoding=encoding) as f:
            yield f
            f.flush()
            os.fsync(f.fileno())
        tmp_path.chmod(0o666 & ~_current_umask())
        tmp_path.replace(target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def load_as_json_using_schema(filename: str, schemafile: str) -> JsonDict:
    if filename.endswith('.xml'):
        json_string = convert(filename, schemafile)
        json_input: JsonDict = json.loads(json_string)
        return json_input
    elif filename.endswith('.json'):
        with open(filename) as f:
            json_from_file: JsonDict = json.load(f)
            return json_from_file
    else:
        raise ValueError(f'Unsupported input file: {filename}')


def find(a_dict: JsonDict, simplified_xpath: str, default_value: Any = None) -> Any:
    paths = simplified_xpath.split('/')
    elem: Any = a_dict
    for path in paths:
        elem = elem.get(path) if isinstance(elem, dict) else elem
        if elem is None:
            return default_value

    return elem


def xpath_dict(data: JsonDict, path: str) -> Any:
    """
    Simple XPath-like lookup for nested dict/list structures.

    Supported:
    - "/" path separator
    """

    parts = [p for p in path.strip('/').split('/') if p]

    def _search(current: Any, remaining: list[str]) -> Any:
        if not remaining:
            if isinstance(current, list):
                return current
            else:
                return [current]

        key = remaining[0]
        rest = remaining[1:]
        results = []

        if isinstance(current, dict):
            if key in current:
                results.extend(_search(current[key], rest))

        elif isinstance(current, list):
            try:
                idx = int(key)
                if 0 <= idx < len(current):
                    results.extend(_search(current[idx], rest))
            except ValueError:
                for item in current:
                    results.extend(_search(item, remaining))

        return results

    return _search(data, parts)


def replace(
    value: Any,
    current_key: str | None,
    renamings: dict[str, str],
    value_transforms: ValueTransform,
    keys_to_drop: dict[str, list[str]],
    type_mappings: dict[str, str],
    keys_to_pull_up: dict[str, None | list[str]],
) -> Any:
    # renamings: dict of old keys which shall be replaced by new keys
    # keys_to_drop: dict of keys which should be removed from dicts, if their parent key equals keys_to_drop[key]'s value (or value is None)
    # type_mappings: dict of type values which, if present as 'type': type_mapping_key will result in an object {type_mapping_value: {} }
    # keys_to_pull_up: list of keys, which will be replaced by the key/value pairs of its value dict
    if isinstance(value, dict):
        # iterate over keys
        new_dict = {}
        for key in value:
            if (
                value[key] is not None
                and not (key in keys_to_drop and (len(keys_to_drop[key]) == 0 or current_key in keys_to_drop[key]))
                and not (key == 'type' and value['type'] in type_mappings)
            ):
                replaced = replace(
                    value[key],
                    key,
                    renamings,
                    value_transforms,
                    keys_to_drop,
                    type_mappings,
                    keys_to_pull_up,
                )

                new_dict[renamings.get(key, key)] = replaced

        for parent_key, children_keys in keys_to_pull_up.items():
            if parent_key in new_dict:
                if children_keys and len(children_keys) > 0:
                    # copy only intended children
                    for child_key in children_keys:
                        if child_key in new_dict[parent_key]:
                            new_dict[child_key] = new_dict[parent_key].pop(child_key)
                else:
                    # copy only intended children
                    dict_to_merge = new_dict.pop(parent_key)
                    new_dict = new_dict | dict_to_merge

        if '@xsi:type' in value and value['@xsi:type'] in type_mappings:
            new_dict = {type_mappings[value['@xsi:type']]: new_dict}

        if current_key is not None and current_key in value_transforms:
            return value_transforms[current_key](new_dict)
        return new_dict
    if isinstance(value, list):
        return [
            replace(
                v,
                current_key,
                renamings,
                value_transforms,
                keys_to_drop,
                type_mappings,
                keys_to_pull_up,
            )
            for v in value
            if v is not None
        ]
    else:
        return value_transforms[current_key](value) if current_key is not None and current_key in value_transforms else value
