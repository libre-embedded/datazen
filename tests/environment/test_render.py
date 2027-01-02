"""
datazen - Tests for the 'RenderEnvironment' class mixin.
"""

# built-in
import os
from typing import Any

# third-party
import jinja2

# module under test
from datazen.environment.integrated import Environment, from_manifest

# internal
from ..resources import get_resource, injected_content, scoped_environment


def test_render_simple():
    """Test that rendering isn't always necessary."""

    with scoped_environment() as env:
        assert env.render("test.md") == (True, True)
        assert env.render("test.py") == (True, True)
        env.write_cache()
        new_env = from_manifest(get_resource("manifest.yaml", True))
        assert new_env.render("test.md") == (True, False)
        assert new_env.render("test.py") == (True, False)


def test_render_children():
    """
    Test render targets used to validate behavior of the 'children' key.
    """

    with scoped_environment() as env:
        assert env.group("test-children") == (True, True)


def test_render_template_inheritance():
    """Test that templates leveraging 'extends' capability works."""

    with scoped_environment() as env:
        assert env.group("render-inheritance") == (True, True)
        assert env.render("child.html") == (True, False)

        # Ensure that an update to an inherited template results in a fresh
        # render.
        path = os.path.join("templates", "base.html.j2")
        with injected_content(path) as base:
            base.write("empty" + os.linesep)
            new_env = from_manifest(get_resource("manifest.yaml"))
            assert new_env.render("child.html") == (True, True)

        # Render again so the correct output persists.
        new_env = from_manifest(get_resource("manifest.yaml"))
        assert new_env.render("child.html") == (True, True)


def test_render_common_template_dep():
    """
    Make sure that a render task can't consume the state of a template change
    for other tasks that depend on that same change.
    """

    with scoped_environment() as env:
        # perform renders
        assert env.render("test") == (True, True)
        assert env.render("render2") == (True, True)
        env.write_cache()

        # change the template contents
        path = os.path.join("templates2", "test.j2")
        with injected_content(path, True) as template:
            template.write("test_asdf" + os.linesep)

            # update the template and re-load the manifest
            new_env = from_manifest(get_resource("manifest.yaml", True))
            assert new_env.render("test") == (True, True)
            assert new_env.render("test") == (True, False)
            assert new_env.render("render2") == (True, True)
            assert new_env.execute_targets(["renders-test", "renders-render2"])
            assert new_env.group("render_test") == (True, True)
            assert new_env.group("render_test") == (True, False)

            new_env.restore_cache()


def test_render_error_context(caplog, tmp_path):
    """Identify the failing template and keep the caller's data clean."""
    (tmp_path / "example.j2").write_text("line one\n{{ missing }}")
    template = jinja2.Environment(
        loader=jinja2.FileSystemLoader(tmp_path),
        undefined=jinja2.StrictUndefined,
    ).get_template("example.j2")
    data: dict[str, Any] = {}
    entry = {"name": "report", "indent": 0}
    result = Environment().perform_render(template, {}, None, entry, data)
    assert not result.success
    assert "report" in caplog.text
    assert "example.j2:2" in caplog.text
    assert "missing" in caplog.text
    assert not data


def test_template_syntax_error(caplog):
    """Show the source location even when loading fails before rendering."""
    with (
        scoped_environment() as env,
        injected_content("templates/test.md.j2") as source,
    ):
        source.write("first line\n{% broken %}\n")
        source.flush()
        assert not env.render("test.md").success
    assert "test.md.j2:2" in caplog.text
    assert "broken" in caplog.text
