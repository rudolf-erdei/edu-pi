"""Dashboard card order: teacher-chosen, stored per install.

The order lives in a SiteSetting rather than a model: it is one short list,
edited as a whole, with no per-row data to query. New plugins land after the
saved ones, so an update never hides a freshly installed app at the bottom of
a remembered list.
"""

import json

import pytest
from django.core.cache import cache
from django.urls import reverse

from core.plugin_system.base import PluginBase, plugin_manager
from core.plugin_system.settings import SiteSettings

ORDER_KEY = "tinko.home.plugin_order"


class Card(PluginBase):
    author = "Tests"
    version = "1.0.0"
    icon = "book"

    def __init__(self, path, name, show=True):
        super().__init__(path)
        self.name = name
        self.description = f"{name} description"
        self.show_on_home = show


@pytest.fixture(autouse=True)
def fresh_order_cache():
    cache.delete(f"site_setting:{ORDER_KEY}")
    yield
    cache.delete(f"site_setting:{ORDER_KEY}")


def _only(monkeypatch, *plugins):
    monkeypatch.setattr(plugin_manager, "load_all", lambda: None)
    monkeypatch.setattr(
        plugin_manager,
        "get_enabled_plugins",
        lambda: {plugin.plugin_path: plugin for plugin in plugins},
    )


@pytest.mark.django_db
def test_cards_follow_the_saved_order(client, monkeypatch):
    alpha = Card("plugins.acme.alpha", "Alpha")
    beta = Card("plugins.acme.beta", "Beta")
    _only(monkeypatch, alpha, beta)
    SiteSettings.set(ORDER_KEY, [beta.plugin_path, alpha.plugin_path])

    page = client.get("/").content.decode()

    assert page.index("Beta") < page.index("Alpha")


@pytest.mark.django_db
def test_a_new_plugin_lands_after_the_remembered_ones(client, monkeypatch):
    alpha = Card("plugins.acme.alpha", "Alpha")
    zulu = Card("plugins.acme.zulu", "Zulu")
    _only(monkeypatch, alpha, zulu)
    SiteSettings.set(ORDER_KEY, [zulu.plugin_path])

    page = client.get("/").content.decode()

    assert page.index("Zulu") < page.index("Alpha")


@pytest.mark.django_db
def test_hidden_plugins_are_not_part_of_the_order(client, monkeypatch):
    alpha = Card("plugins.acme.alpha", "Alpha")
    hidden = Card("plugins.acme.hidden", "Hidden", show=False)
    _only(monkeypatch, alpha, hidden)

    resp = client.post(
        reverse("home_reorder"),
        data=json.dumps({"ids": [hidden.plugin_path, alpha.plugin_path]}),
        content_type="application/json",
    )

    assert resp.status_code == 400
    assert SiteSettings.get(ORDER_KEY, []) == []


@pytest.mark.django_db
def test_reorder_saves_the_posted_order(client, monkeypatch):
    alpha = Card("plugins.acme.alpha", "Alpha")
    beta = Card("plugins.acme.beta", "Beta")
    _only(monkeypatch, alpha, beta)

    resp = client.post(
        reverse("home_reorder"),
        data=json.dumps({"ids": [beta.plugin_path, alpha.plugin_path]}),
        content_type="application/json",
    )

    assert resp.status_code == 200
    assert SiteSettings.get(ORDER_KEY, []) == [beta.plugin_path, alpha.plugin_path]


@pytest.mark.django_db
def test_reorder_refuses_unknown_ids_and_get(client, monkeypatch):
    alpha = Card("plugins.acme.alpha", "Alpha")
    _only(monkeypatch, alpha)

    resp = client.post(
        reverse("home_reorder"),
        data=json.dumps({"ids": ["plugins.acme.nope"]}),
        content_type="application/json",
    )

    assert resp.status_code == 400
    assert client.get(reverse("home_reorder")).status_code == 405


def test_reorder_requires_csrf():
    from django.test import Client

    strict = Client(enforce_csrf_checks=True)

    resp = strict.post(
        reverse("home_reorder"),
        data=json.dumps({"ids": []}),
        content_type="application/json",
    )

    assert resp.status_code == 403
