"""
End-to-end tests with the real mosparo frontend and a fake mosparo installation,
see tests/django_test_project/fake_mosparo.py. Run them with ``tox -e e2e``.
"""

import os
import re

import pytest

pytest.importorskip("playwright")

from playwright.sync_api import expect

from tests.django_test_project import fake_mosparo

pytestmark = pytest.mark.e2e

# Playwright's sync API runs an event loop, the live server isn't async.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture
def page(page):
    errors = []
    page.on("pageerror", errors.append)
    yield page
    assert errors == []


def fill_contact_form(form, *, nickname=""):
    form.locator("[name$=name]").first.fill("Jane Doe")
    form.locator("[name$=email]").fill("jane@example.com")
    form.locator("[name$=message]").fill("Hello\nthere")
    form.locator("[name$=tags]").select_option(["x", "z"])
    form.locator("[name$=size][value=m]").check()
    form.locator("[name$=appointment_0]").fill("2026-12-24")
    form.locator("[name$=appointment_1]").fill("18:00")
    form.locator("[name$=birthday_day]").select_option("24")
    form.locator("[name$=birthday_month]").select_option("12")
    form.locator("[name$=birthday_year]").select_option("2026")
    form.locator("[name$=nickname]").fill(nickname)


def verify_and_submit(form):
    box = form.locator("[data-mosparo-uuid]")
    # The frontend requests a submit token when it's initialized
    expect(form.locator("[name=_mosparo_submitToken]")).not_to_have_value("")
    box.locator(".mosparo__checkbox").click()
    expect(box).to_have_class(re.compile(r"\bmosparo__checked\b"))
    form.locator("button[type=submit]").click()


def test_contact_form(live_server, page):
    page.goto(f"{live_server.url}/contact/?ignored=nickname")
    form = page.locator("form")
    fill_contact_form(form, nickname="Janie")
    verify_and_submit(form)

    expect(page.locator("#result")).to_have_text("valid")
    # The backend sent the same fields as the frontend collected, without the
    # ignored, hidden, disabled, checkbox, radio and password inputs
    assert set(fake_mosparo.verifications[-1]["sent"]) == {
        "name",
        "email",
        "website",
        "message",
        "topic",
        "tags",
        "reply",
        "appointment_0",
        "appointment_1",
        "birthday_month",
        "birthday_day",
        "birthday_year",
    }


def test_field_ignored_in_the_frontend_only(live_server, page):
    # The frontend ignores the nickname (the page adds the ignored class with
    # JavaScript), but the backend doesn't know that and sends it
    page.goto(f"{live_server.url}/contact/")
    form = page.locator("form")
    fill_contact_form(form, nickname="Janie")
    verify_and_submit(form)

    expect(page.locator(".errorlist")).to_contain_text(
        "The spam protection could not verify the data."
    )


def test_several_forms(live_server, page):
    page.goto(f"{live_server.url}/contact/?ignored=nickname&prefix=a&prefix=b")

    # Both boxes are initialized
    expect(page.locator("#id_a-mosparo")).to_have_class(
        re.compile(r"\bmosparo__container\b")
    )
    form = page.locator("form").nth(1)
    expect(form.locator("#id_b-mosparo")).to_have_class(
        re.compile(r"\bmosparo__container\b")
    )

    fill_contact_form(form)
    verify_and_submit(form)
    expect(page.locator("#result")).to_have_text("valid b")


def test_unreachable_mosparo(live_server, page):
    page.goto(f"{live_server.url}/unreachable/")

    box = page.locator("[data-mosparo-uuid]")
    expect(box).to_have_attribute("role", "alert")
    expect(box).to_contain_text("The spam protection could not be loaded.")
