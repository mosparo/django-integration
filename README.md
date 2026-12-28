&nbsp;
<p align="center">
    <img src="https://github.com/mosparo/mosparo/blob/master/assets/images/mosparo-logo.svg?raw=true" alt="mosparo logo contains a bird with the name Mo and the mosparo text"/>
</p>

<h1 align="center">
    Integration for Django
</h1>
<p align="center">
    This Django app offers the needed field and widget class to add mosparo to your Django form.
</p>

-----

## Description

With this Django app, you can protect your forms with mosparo. Install the app, configure it and add the field to your forms.

## How to use

Please see our [How to use](https://mosparo.io/how-to-use/) introduction on our website to learn how to use mosparo in your form.

In step 3 of the how-to-use explanation, you must integrate mosparo into your website. Please follow the [Installation](#installation) part below for this process.

In step 4 of the how-to-use explanation, you must connect your website with your mosparo project. Please follow the [Usage](#usage) part below.

## Installation

### Install using pip

Install this app by using pip:

```commandline
pip install mosparo_django
```

### Build from source

You need the module `build` to build the module from source.

1. Clone the repository
2. Build the package
```commandline
python -m build
```
3. Install the package
```commandline
pip install dist/mosparo_django-2.0.0-py3-none-any.whl
```

## Usage

1. Create a project in your mosparo installation
2. Edit the `settings.py` file of your project
2. Add the mosparo integration to the list of enabled apps:
```python
INSTALLED_APPS = [
    # ...
    "mosparo_django",
]
```
3. Specify the configuration for mosparo:
```python
MOSPARO_HOST = "https://..."
MOSPARO_UUID = "..."
MOSPARO_PUBLIC_KEY = "..."
MOSPARO_PRIVATE_KEY = "..."
# Optional, True by default, or the path of a CA bundle
MOSPARO_VERIFY_SSL = True
# Optional, in seconds or a (connect, read) tuple, None waits without a limit
MOSPARO_TIMEOUT = 10
```
4. Add the mosparo field to your form:
```python
from django import forms
from mosparo_django.fields import MosparoField


class Form(forms.Form):
    # Your other fields...
    mosparo = MosparoField()
```
The field has no label by default, which is important for the invisible mode of mosparo. Pass `label` if you want to show one.

5. The field needs the script `mosparo_django/box.js` from your static files. Make sure that `django.contrib.staticfiles` is in your `INSTALLED_APPS` (the default in new Django projects), and run `collectstatic` when you deploy your project:
```commandline
python manage.py collectstatic
```
Without the script, the mosparo box stays empty and the form can't be verified. The development server (`runserver`) serves the script automatically if `DEBUG` is enabled.

6. Test your form and verify that everything works correctly and you see the submission in mosparo.

### Static files and Content Security Policy

The field renders a `<div>` with the connection details in data attributes and includes the script `mosparo_django/box.js` from your static files, there is no inline JavaScript. The script loads the mosparo frontend from your mosparo host. With a Content Security Policy, allow scripts from your static files and from the mosparo host. mosparo also needs `connect-src`, `style-src`, and `img-src` (if the mosparo logo is enabled).

### Verification

The field verifies the submitted data with mosparo when the form is validated (for example, when calling `form.is_valid()`). If the verification fails, the error is attached to the mosparo field. No changes to the form class are needed, any `django.forms.Form` works.

### Fields sent to mosparo

The mosparo frontend collects the fields of the rendered form, and mosparo only accepts the submission if the backend sends exactly the same fields. The field therefore decides by the rendered HTML input type of each widget which fields it sends to mosparo:

- Inputs of the types `password`, `file`, `hidden`, `checkbox`, and `radio` are ignored, like in the frontend (e.g. `PasswordInput`, `FileInput`, `HiddenInput`, `CheckboxInput`, `RadioSelect`, `CheckboxSelectMultiple`).
- Inputs of the types `submit`, `reset`, and `button` are ignored, because the frontend doesn't collect them.
- Fields disabled in Django (`disabled=True` on the field, or the `disabled` attribute on its widget) are ignored, because browsers don't submit them. The widget configures the frontend to skip them as well. Fields which are only disabled in the browser (for example, with JavaScript) will fail in the verification, because the backend still expects them. Please use `callback_after_prepare_form_data` (see [Filter the field types and form data](#filter-the-field-types-and-form-data)) to remove them from `required_fields` and `verifiable_fields` if they are missing in `form_data`.
- All other fields are sent, including `<select>` and `<textarea>`. This also applies to a `NullBooleanField` or a `BooleanField` with a `Select` widget.
- Widgets which render several inputs (e.g. `SplitDateTimeWidget` or `SelectDateWidget`) are handled input by input, using the rendered names like `appointment_0` and `appointment_1`.
- The selected options of a `<select multiple>` (e.g. `MultipleChoiceField`) are sent as a list, like the frontend collects them.

To ignore any other field, add the CSS class `mosparo__ignored-field` to its widget:

```python
email = forms.EmailField(
    widget=forms.EmailInput(attrs={"class": "mosparo__ignored-field"}),
)
```

The class has to be set on the widget in the form class. A class that is only added in the template (e.g. by a template tag) or with JavaScript isn't visible to the backend, the verification would fail. List such fields in `ignored_fields` instead, prefixes are added automatically:

```python
mosparo = MosparoField(ignored_fields=["comment"])
```

Fields listed in `ignored_fields` have to be ignored by the frontend as well, otherwise the verification fails.

If you changed the field selector of the mosparo frontend, the backend has to send the same fields. Use `callback_after_prepare_form_data` (see below) to adjust the form data accordingly.

### Specify the connection details on the field

You can also specify the connection details on the field. For that, please add the field to your form and specify the connection settings by setting the parameters `mosparo_host`, `mosparo_uuid`, `mosparo_public_key`, `mosparo_private_key`, `mosparo_verify_ssl`, and `mosparo_timeout`. The UUID, the public and the private key belong to one project, so either pass all three or none of them; passing only some of them raises an `ImproperlyConfigured` error. The settings aren't needed for values which are passed to the field.

```python
from django import forms
from mosparo_django.fields import MosparoField


class Form(forms.Form):
    # Your other fields...
    mosparo = MosparoField(
        mosparo_uuid="123",
        mosparo_public_key="test_key",
        mosparo_private_key="private_key",
    )
```

### Filter the field types and form data

The MosparoField offers some callback methods to adjust the behavior of the field.

```python
from django import forms
from mosparo_django.fields import MosparoField


class Form(forms.Form):
    # Your other fields...
    mosparo = MosparoField(
        callback_verifiable_field_types=None,
        callback_after_prepare_form_data=None,
        ignored_fields=None,
    )
```

| Argument name                      | Description                                                                                                                                          |
|------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------|
| `callback_verifiable_field_types`  | Gets and returns a list of field or widget classes which are verifiable, including their subclasses (Example: `forms.TextInput`)                    |
| `callback_after_prepare_form_data` | Gets the dict with all prepared form data, the required field names, and the verifiable field names as argument and expects the same to be returned. |
| `ignored_fields`                   | A list of form field names which aren't sent to mosparo (Example: `["comment"]`), see [Fields sent to mosparo](#fields-sent-to-mosparo).            |

For example, to support fields which are disabled with JavaScript:

```python
def skip_missing_fields(data):
    for key in ("required_fields", "verifiable_fields"):
        data[key] = [name for name in data[key] if name in data["form_data"]]
    return data


class Form(forms.Form):
    # Your other fields...
    mosparo = MosparoField(callback_after_prepare_form_data=skip_missing_fields)
```

## Upgrade from 1.x to 2.0

- Python 3.10 or newer and Django 5.2 or newer are required.
- `mosparo-api-client` 1.2 or newer is required. Requests to mosparo now time out after 10 seconds, after which the field shows the "currently unavailable" error. Use the setting `MOSPARO_TIMEOUT` or the argument `mosparo_timeout` to change this.
- `mosparo_django.forms.MosparoForm` was removed. Use a regular `django.forms.Form`, the `MosparoField` verifies the submission itself. Remove manual calls of `verify_data()` in `Form.clean()`, they aren't needed anymore.
- If the verification fails, the error is attached to the mosparo field instead of the non-field errors.
- The argument `mosparo_timeout` was added to configure the timeout of the connection to the mosparo server.
- The configuration is checked when a `MosparoField` is created instead of when `mosparo_django` is imported. The settings are only required for values which aren't passed to the field, `MOSPARO_TIMEOUT` is checked as well, and `MOSPARO_VERIFY_SSL` also accepts the path of a CA bundle.
- Passing only some of `mosparo_uuid`, `mosparo_public_key` and `mosparo_private_key` raises an `ImproperlyConfigured` error. Before, the values were silently replaced by the settings.
- `MosparoField` only accepts keyword arguments. Positional arguments used to be assigned to the connection details in order, e.g. `MosparoField("Spam protection")` used the label as the mosparo host; they now raise a `TypeError`.
- The argument `callback_ignored_field_types` was removed. Fields are now ignored by their rendered HTML input type (see [Fields sent to mosparo](#fields-sent-to-mosparo)). To ignore additional fields, add the CSS class `mosparo__ignored-field` to the widget.
- A `NullBooleanField` and a `BooleanField` with a `Select` widget are now sent to mosparo, because the frontend collects them as well.
- Fields with a `MultiWidget` or a `SelectDateWidget` are now sent with the names of their rendered inputs (e.g. `appointment_0`, `appointment_1`). Before, the verification of forms with such fields failed.
- `callback_verifiable_field_types` only accepts field or widget classes. Class names as strings raise an `ImproperlyConfigured` error.
- `mosparo_django.config.FrontendConfig`, `MosparoWidget.set_frontend_config()` and the `MosparoField` methods `get_mosparo_host()`, `get_mosparo_uuid()` and `get_mosparo_public_key()` were removed. Use the attributes `mosparo_host`, `mosparo_uuid` and `mosparo_public_key` of the field or the widget instead.
- The widget renders a `<div>` with data attributes and includes `mosparo_django/box.js` from the static files instead of an inline script, so it works with a Content Security Policy. If you override the template `mosparo/box.html`, update it accordingly. The box uses the id of the field (e.g. `id_mosparo`) instead of a random `mosparo-box-…` id, which was the same for all instances of a form class, so only the first of several forms on a page worked. Run `python manage.py collectstatic` after the upgrade, otherwise the mosparo box stays empty.
- A `label` passed to `MosparoField` is shown. Before, the label was always removed, the field still has no label by default.
- Fields disabled in Django are no longer verified. Before, the mosparo frontend sent these fields to mosparo, but the backend didn't, so the verification of forms with disabled fields failed.
- `MosparoField` is a `django.forms.Field` instead of a `BooleanField`, and its value in `cleaned_data` is `True` after a successful verification (before: `False`).
- `requests` is no longer a direct dependency, the mosparo API client turns all connection errors into a `MosparoException`.
- The field no longer sets the undocumented attribute `form.valid`. Use `form.is_valid()` or `form.errors` instead.

## License

mosparo Integration for Django is open-sourced software licensed under the [MIT License](https://opensource.org/licenses/MIT).
Please see the [LICENSE](LICENSE) file for the full license.

## Contributing

### Tests

Run the tests with `tox`. The end-to-end tests (`tox -e e2e`) submit forms in Chromium with the real mosparo frontend and a fake mosparo installation (`tests/django_test_project/fake_mosparo.py`), which only accepts a submission if the backend sends exactly the fields the frontend collected.

### Translate mosparo Integration for Django

We're using [Weblate](https://weblate.org/) to translate the mosparo Integration for Django. If you want to help translate the mosparo Integration for Django, please head over to our Weblate project: https://hosted.weblate.org/projects/mosparo/integration_django/

#### List of translators

| Language  | Language Code | Contributors                                                             |
|-----------|---------------|--------------------------------------------------------------------------------------------------------------------------|
| German    | de            | mosparo Core Developers                                                  |
| Spanish  | es            | [netvicious](https://hosted.weblate.org/user/netvicious/)                 |
| Estonian  | et            | [jrthwlate](https://hosted.weblate.org/user/jrthwlate/)                  |
| French    | fr            | [Bamowen](https://hosted.weblate.org/user/Bamowen/), [ArkaKhorchidian](https://hosted.weblate.org/user/ArkaKhorchidian/) |
| Croatian  | hr            | [milotype](https://hosted.weblate.org/user/milotype/)                    |
| Korean    | ko            | [MarongHappy](https://hosted.weblate.org/user/MarongHappy/)              |
| Tamil     | ta            | [TamilNeram](https://hosted.weblate.org/user/TamilNeram/)                |
| Turkish   | tr            | [ersen](https://hosted.weblate.org/user/ersen/), mosparo Core Developers |
| Ukrainian | uk            | [kefir2105](https://hosted.weblate.org/user/kefir2105/)                  |

Thank you for helping to make the mosparo Integration for Django better.
