"""
datazen - Tests for the 'CommandEnvironment' class mixin.
"""

# built-in
from subprocess import CompletedProcess
from unittest.mock import patch

# third-party
from vcorelib.task.subprocess.run import is_windows

# module under test
from datazen.environment.integrated import Environment, from_manifest

# internal
from ..resources import get_resource, scoped_environment


def test_command_duplicate_matches():
    """Test a scenario where two target patterns match a String."""

    with scoped_environment() as env:
        assert env.command("bad-pattern-test-asdf") == (False, False)


def test_command_basic():
    """Test basic commanding functionality."""

    with scoped_environment() as env:
        assert env.command("windows") == (True, True)
        if not is_windows():
            # run a command
            assert env.command("a") == (True, True)
            assert env.command("b") == (True, True)
            assert env.command("a") == (True, False)
            assert env.command("false") == (False, True)

            # test templated commands
            assert env.command("echo-asdf") == (True, True)
            assert env.command("echo-asdf") == (True, False)
            assert env.command("echo-asdfasdf") == (True, True)
            assert env.command("echo-asdfasdf") == (True, False)
            assert env.command("ECHO-asdf") == (False, False)

            env.write_cache()
            new_env = from_manifest(get_resource("manifest.yaml", True))
            assert new_env.command("a") == (True, False)


def test_failed_command_reports_target_and_retries(caplog, tmp_path):
    """A failed result must not satisfy the next request."""
    env = Environment()
    env.init_cache(str(tmp_path))
    entry = {"name": "generate", "command": "tool"}
    failure = CompletedProcess(["tool"], 7, b"", b"missing input")
    with patch("subprocess.run", return_value=failure) as run:
        assert not env.valid_command(entry, "test").success
        assert not env.valid_command(entry, "test").success
        assert run.call_count == 2
    assert "generate" in caplog.text
    assert "missing input" in caplog.text
    assert "exit code 7" in caplog.text


def test_command_start_failure(caplog, tmp_path):
    """Report the task and executable when the OS cannot start a command."""
    env = Environment()
    env.init_cache(str(tmp_path))
    entry = {"name": "generate", "command": "missing-tool"}
    with patch("subprocess.run", side_effect=FileNotFoundError("not found")):
        assert not env.valid_command(entry, "test").success
    assert "generate" in caplog.text
    assert "missing-tool" in caplog.text
    assert "not found" in caplog.text
