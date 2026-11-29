"""Where a plugin appears: the Home card and the navbar.

The old `register_admin_menu()` wrote into a list nothing read; these tests
pin the replacement — a class attribute for the Home card and an explicit,
optional nav declaration — so a plugin can stay reachable by URL without
being advertised.
"""

import pytest

from core.plugin_system.base import PluginBase, plugin_manager


class DemoShelf(PluginBase):
    """A plugin that is only as visible as it declares itself to be."""

    name = "Demo Shelf"
    description = "A shelf of demos"
    author = "Tests"
    version = "1.0.0"
    icon = "book"

    def __init__(self, path="plugins.acme.demo"):
        super().__init__(path)


def test_a_plugin_is_on_home_unless_it_opts_out():
    assert DemoShelf().show_on_home is True


def test_nav_items_are_opt_in_and_sorted_by_order_then_label():
    plugin = DemoShelf()
    assert plugin.get_nav_items() == []

    plugin.register_nav_item("Beta", "/beta/", order=20)
    plugin.register_nav_item("Alpha", "/alpha/", order=10)
    plugin.register_nav_item("Aardvark", "/aard/", order=10)

    assert [item["label"] for item in plugin.get_nav_items()] == [
        "Aardvark",
        "Alpha",
        "Beta",
    ]
    assert plugin.get_nav_items()[0]["url"] == "/aard/"


def _only(monkeypatch, plugin):
    monkeypatch.setattr(plugin_manager, "load_all", lambda: None)
    monkeypatch.setattr(
        plugin_manager, "get_enabled_plugins", lambda: {"plugins.acme.demo": plugin}
    )


@pytest.mark.django_db
def test_home_shows_a_plugin_that_keeps_the_default(client, monkeypatch):
    _only(monkeypatch, DemoShelf())

    assert "Demo Shelf" in client.get("/").content.decode()


@pytest.mark.django_db
def test_home_hides_a_plugin_that_opts_out(client, monkeypatch):
    plugin = DemoShelf()
    plugin.show_on_home = False
    _only(monkeypatch, plugin)

    page = client.get("/").content.decode()

    assert "Demo Shelf" not in page


@pytest.mark.django_db
def test_the_navbar_shows_declared_items_and_nothing_otherwise(client, monkeypatch):
    plugin = DemoShelf()
    _only(monkeypatch, plugin)

    assert 'id="plugin-nav"' not in client.get("/").content.decode()

    plugin.register_nav_item("Demos", "/plugins/acme/demo/", icon="book", order=5)
    page = client.get("/").content.decode()

    assert 'id="plugin-nav"' in page
    assert 'href="/plugins/acme/demo/"' in page
    assert "Demos" in page


@pytest.mark.django_db
def test_a_hidden_plugin_can_still_declare_a_navbar_link(client, monkeypatch):
    plugin = DemoShelf()
    plugin.show_on_home = False
    plugin.register_nav_item("Demos", "/plugins/acme/demo/")
    _only(monkeypatch, plugin)

    page = client.get("/").content.decode()

    assert "Demo Shelf" not in page
    assert "Demos" in page
