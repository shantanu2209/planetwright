"""A settings file that can't be read gives one clear line naming the file, not a traceback."""
import pytest

from planetwright import load_settings
from planetwright.cli import main


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def test_byte_order_mark_works(tmp_path):
    path = write(tmp_path, "bom.json", b'\xef\xbb\xbf{"relief": {"half_km": 90.0}}')
    assert load_settings(path)["relief"]["half_km"] == 90.0


@pytest.mark.parametrize("data", ['[1, 2]', '3', 'null', '"planet"'])
def test_top_level_must_be_an_object(tmp_path, data):
    path = write(tmp_path, "flat.json", data)
    with pytest.raises(ValueError, match="flat.json"):
        load_settings(path)


def test_group_must_be_an_object(tmp_path):
    path = write(tmp_path, "group.json", '{"relief": 3}')
    with pytest.raises(ValueError, match=r"group\.json: setting relief must be a group"):
        load_settings(path)


def test_malformed_json_names_the_file_and_place(tmp_path):
    path = write(tmp_path, "comma.json", '{"relief": {"half_km": 90.0,}}')
    with pytest.raises(ValueError, match=r"comma\.json: line 1, column \d+"):
        load_settings(path)


def test_missing_file_names_the_file(tmp_path):
    with pytest.raises(ValueError, match="missing.json"):
        load_settings(tmp_path / "missing.json")


def test_cli_exits_2_with_one_line(tmp_path, capsys):
    path = write(tmp_path, "flat.json", '[1, 2]')
    assert main(["1", "--settings", str(path)]) == 2
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and "flat.json" in lines[0]

def test_out_of_range_value_names_the_file(tmp_path, capsys):
    path = write(tmp_path, "negative.json", '{"relief": {"half_km": -1}}')
    with pytest.raises(ValueError, match=r"negative\.json: .*relief\.half_km"):
        load_settings(path)
    assert main(["1", "--settings", str(path)]) == 2
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and str(path) in lines[0] and "relief.half_km" in lines[0]
