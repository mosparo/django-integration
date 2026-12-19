from mosparo_django.widgets import MosparoWidget


def test_mosparo_widget():
    mw = MosparoWidget()
    mw.mosparo_host = "https://test.local"
    mw.mosparo_uuid = "test_uuid"
    mw.mosparo_public_key = "test_public_key"

    context = mw.get_context("test", {}, {})

    assert "https://test.local" == context["mosparo_host"]
    assert "test_uuid" == context["mosparo_uuid"]
    assert "test_public_key" == context["mosparo_public_key"]
    assert "mosparo/box.html" == mw.template_name


def test_mosparo_widget_render_shows_error_when_script_fails_to_load():
    mw = MosparoWidget()
    mw.mosparo_host = "https://test.local"
    mw.mosparo_uuid = "test_uuid"
    mw.mosparo_public_key = "test_public_key"

    html = mw.render("test", None)

    assert f'id="mosparo-box-{mw.uuid}"' in html
    assert 'el.addEventListener("error", showLoadError)' in html
    assert "The spam protection could not be loaded." in html
