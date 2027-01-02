"""Test output permissions on generated and cached files."""

# built-in
import os
from stat import S_IMODE
from unittest.mock import patch

# third-party
import pytest

# module under test
from datazen.environment.integrated import from_manifest
from datazen.environment.manifest import validate_manifest


@pytest.mark.parametrize("operation", ["renders", "compiles"])
def test_output_mode_schema(operation):
    """Accept quoted octal permissions, without special bits."""

    for mode in ("755", "0755", "0000", "0640"):
        entry = {"name": "a", "output_mode": mode}
        assert validate_manifest({operation: [entry]})
    for mode in (755, "888", "4755", "75", "-1", "rwx"):  # type: ignore
        entry = {"name": "a", "output_mode": mode}
        assert not validate_manifest({operation: [entry]})


def test_output_modes(tmp_path):
    """Set permissions on files, not on in-memory renders."""

    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "run.sh.j2").write_text("#!/bin/sh\necho hello\n")
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text("""\
output_dir: out
compiles:
  - name: settings
    output_path: config
    output_type: json
    output_mode: "640"
    append: true
renders:
  - name: run.sh
    output_path: start.sh
    output_mode: "0755"
  - name: virtual
    key: run.sh
    output_mode: "0700"
    no_file: true
  - name: default
    key: run.sh
""")
    env = from_manifest(str(manifest))
    script = tmp_path / "out" / "start.sh"
    config = tmp_path / "out" / "config.json"
    with patch("os.chmod", wraps=os.chmod) as chmod:
        assert env.render("run.sh").success
        if os.name == "nt":
            chmod.assert_called_with(str(script), 0o755)
        assert env.compile("settings").success
        if os.name == "nt":
            chmod.assert_called_with(str(config), 0o640)
        chmod.reset_mock()
        assert env.render("virtual").success
        assert env.render("default").success
        chmod.assert_not_called()

    before = config.read_bytes()
    if os.name == "posix":
        assert S_IMODE(script.stat().st_mode) == 0o755
        assert S_IMODE(config.stat().st_mode) == 0o640
        script.chmod(0o600)
        config.chmod(0o600)

    # Reuse the content cache even when permissions need repairing.
    cached = from_manifest(str(manifest))
    assert cached.render("run.sh") == (True, False)
    assert cached.compile("settings") == (True, False)
    assert config.read_bytes() == before
    if os.name == "posix":
        assert S_IMODE(script.stat().st_mode) == 0o755
        assert S_IMODE(config.stat().st_mode) == 0o640
