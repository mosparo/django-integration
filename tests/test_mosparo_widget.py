import re

from django.forms import Form, formset_factory

from mosparo_django.fields import MosparoField
from mosparo_django.widgets import MosparoWidget


class DummyForm(Form):
    mosparo = MosparoField()


def box_ids(html):
    return re.findall(r'<div id="([^"]+)" data-mosparo-host', html)


def test_mosparo_widget():
    mw = MosparoWidget()
    mw.mosparo_host = "https://test.local"
    mw.mosparo_uuid = "test_uuid"
    mw.mosparo_public_key = "test_public_key"

    context = mw.get_context("test", None, {"id": "id_test"})

    assert "https://test.local" == context["widget"]["mosparo_host"]
    assert "test_uuid" == context["widget"]["mosparo_uuid"]
    assert "test_public_key" == context["widget"]["mosparo_public_key"]
    assert "id_test" == context["box_id"]
    assert "mosparo/box.html" == mw.template_name


def test_mosparo_widget_render():
    html = str(DummyForm()["mosparo"])

    assert box_ids(html) == ["id_mosparo"]
    assert 'data-mosparo-host="https://host.local"' in html
    assert 'data-mosparo-uuid="uuid"' in html
    assert 'data-mosparo-public-key="public_key"' in html
    assert "The spam protection could not be loaded." in html
    # No inline JavaScript, which a Content Security Policy would block
    assert '<script src="/static/mosparo_django/box.js" defer></script>' in html


def test_mosparo_widget_unique_box_ids():
    # The widget is copied for each form instance, the box ids have to differ
    # anyway when several forms are on one page
    html = str(DummyForm(prefix="a")) + str(DummyForm(prefix="b"))
    assert box_ids(html) == ["id_a-mosparo", "id_b-mosparo"]

    html = str(formset_factory(DummyForm, extra=2)())
    assert box_ids(html) == ["id_form-0-mosparo", "id_form-1-mosparo"]

    html = str(DummyForm(auto_id=False)) + str(DummyForm(auto_id=False))
    ids = box_ids(html)
    assert len(set(ids)) == 2
    assert all(box_id.startswith("mosparo-box-") for box_id in ids)


def test_mosparo_widget_escapes_attributes():
    class HostForm(Form):
        mosparo = MosparoField(mosparo_host='https://test.local/?a=1&b="2"')

    html = str(HostForm()["mosparo"])
    assert 'data-mosparo-host="https://test.local/?a=1&amp;b=&quot;2&quot;"' in html
