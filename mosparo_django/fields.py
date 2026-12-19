import logging
import weakref

import requests
from django import forms
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.utils.translation import gettext_lazy as _
from mosparo_api_client import Client, MosparoException

from mosparo_django.widgets import MosparoWidget

logger = logging.getLogger(__name__)

# The mosparo frontend doesn't collect inputs of these types.
SKIPPED_INPUT_TYPES = frozenset({"submit", "reset", "button"})

# The mosparo frontend collects inputs of these types as ignored fields, so
# they aren't part of the verified form data.
IGNORED_INPUT_TYPES = frozenset({"password", "file", "hidden", "checkbox", "radio"})

# Fields with this class are ignored additionally.
IGNORED_FIELD_CLASS = "mosparo__ignored-field"

# The timeout in seconds for the requests to mosparo.
DEFAULT_TIMEOUT = 10


class MosparoField(forms.BooleanField):
    widget = MosparoWidget

    mosparo_host = None
    mosparo_uuid = None
    mosparo_public_key = None
    mosparo_private_key = None
    mosparo_verify_ssl = True
    mosparo_timeout = DEFAULT_TIMEOUT

    callback_verifiable_field_types = None
    callback_after_prepare_form_data = None

    _form = None
    _verified_form = None
    _verification_error = None

    def __init__(
        self,
        *,
        mosparo_host=None,
        mosparo_uuid=None,
        mosparo_public_key=None,
        mosparo_private_key=None,
        mosparo_verify_ssl=None,
        mosparo_timeout=None,
        callback_verifiable_field_types=None,
        callback_after_prepare_form_data=None,
        **kwargs,
    ):
        # No label by default, important for the invisible mode.
        kwargs.setdefault("label", "")
        super().__init__(**kwargs)

        if not isinstance(self.widget, MosparoWidget):
            raise ImproperlyConfigured(
                "The widget must be a subclass of mosparo_django.widgets.MosparoWidget"
            )

        if mosparo_host is None:
            mosparo_host = getattr(settings, "MOSPARO_HOST", None)

        # The UUID and the keys belong to one project, so they are only taken
        # from the settings together.
        project = (mosparo_uuid, mosparo_public_key, mosparo_private_key)
        if all(value is None for value in project):
            mosparo_uuid = getattr(settings, "MOSPARO_UUID", None)
            mosparo_public_key = getattr(settings, "MOSPARO_PUBLIC_KEY", None)
            mosparo_private_key = getattr(settings, "MOSPARO_PRIVATE_KEY", None)
        elif any(value is None for value in project):
            raise ImproperlyConfigured(
                "Pass all of mosparo_uuid, mosparo_public_key and"
                " mosparo_private_key, they belong to one mosparo project."
            )

        if mosparo_verify_ssl is None:
            mosparo_verify_ssl = getattr(settings, "MOSPARO_VERIFY_SSL", True)

        if mosparo_timeout is None:
            mosparo_timeout = getattr(settings, "MOSPARO_TIMEOUT", DEFAULT_TIMEOUT)

        _check_configuration(
            host=mosparo_host,
            uuid=mosparo_uuid,
            public_key=mosparo_public_key,
            private_key=mosparo_private_key,
            verify_ssl=mosparo_verify_ssl,
            timeout=mosparo_timeout,
        )

        self.mosparo_host = mosparo_host
        self.mosparo_uuid = mosparo_uuid
        self.mosparo_public_key = mosparo_public_key
        self.mosparo_private_key = mosparo_private_key
        self.mosparo_verify_ssl = mosparo_verify_ssl
        self.mosparo_timeout = mosparo_timeout

        self.callback_verifiable_field_types = callback_verifiable_field_types
        self.callback_after_prepare_form_data = callback_after_prepare_form_data

        self.widget.mosparo_host = self.mosparo_host
        self.widget.mosparo_uuid = self.mosparo_uuid
        self.widget.mosparo_public_key = self.mosparo_public_key

    def get_bound_field(self, form, field_name):
        # Remember the form so that clean() can verify the whole submission.
        # Each form instance works on its own deep copy of the fields.
        self._form = weakref.ref(form)
        return super().get_bound_field(form, field_name)

    def validate(self, value):
        return True

    def clean(self, value):
        value = super().clean(value)

        form = self._form() if self._form is not None else None
        if form is None:
            raise ImproperlyConfigured(
                "MosparoField can only be cleaned as part of a form."
            )

        self.verify_data(form)
        return value

    def verify_data(self, form: forms.Form):
        # A submission can only be verified once, so the result is remembered
        # for this form instance (e.g. when full_clean() is called again).
        if self._verified_form is not None and self._verified_form() is form:
            if self._verification_error is not None:
                raise self._verification_error
            return

        try:
            self._verify_submission(form)
        except (MosparoException, requests.exceptions.RequestException):
            # mosparo couldn't be reached or returned an invalid response. This
            # isn't a verification result, so it isn't remembered and a later
            # validation of the form asks mosparo again.
            logger.exception("The submission could not be verified with mosparo.")

            raise ValidationError(
                _(
                    "The spam protection is currently unavailable. Please try again later."
                ),
                code="mosparo_unavailable",
            )
        except ValidationError as e:
            self._verification_error = e
            self._verified_form = weakref.ref(form)
            raise

        self._verification_error = None
        self._verified_form = weakref.ref(form)

    def _verify_submission(self, form: forms.Form):
        api_client = Client(
            self.mosparo_host,
            self.mosparo_public_key,
            self.mosparo_private_key,
            self.mosparo_verify_ssl,
            timeout=self.mosparo_timeout,
        )

        if (
            "_mosparo_submitToken" not in form.data
            or "_mosparo_validationToken" not in form.data
        ):
            raise ValidationError(
                _("mosparo specific fields were not found in the submitted data.")
            )

        data = self.prepare_form_data(form)
        submit_token = form.data["_mosparo_submitToken"]
        validation_token = form.data["_mosparo_validationToken"]

        res = api_client.verify_submission(
            data["form_data"], submit_token, validation_token
        )

        if res is not None:
            verified_fields = res.get_verified_fields()
            required_field_difference = set(data["required_fields"]) - set(
                verified_fields.keys()
            )
            verifiable_field_difference = set(data["verifiable_fields"]) - set(
                verified_fields.keys()
            )

            # The submission is only valid if all required and verifiable fields got verified
            if (
                res.is_submittable()
                and not required_field_difference
                and not verifiable_field_difference
            ):
                return

        raise ValidationError(_("The spam protection could not verify the data."))

    def prepare_form_data(self, form: forms.Form):
        data = {"form_data": {}, "required_fields": [], "verifiable_fields": []}

        verifiable_field_types = [
            forms.TextInput,
            forms.Textarea,
            forms.EmailInput,
            forms.URLInput,
        ]
        if self.callback_verifiable_field_types is not None:
            verifiable_field_types = self.callback_verifiable_field_types(
                verifiable_field_types
            )

        verifiable_field_types = _to_type_tuple(verifiable_field_types)

        for key, field in form.fields.items():
            # The mosparo field itself renders no input which the frontend collects.
            if isinstance(field, MosparoField):
                continue

            is_verifiable = isinstance(field, verifiable_field_types) or isinstance(
                field.widget, verifiable_field_types
            )

            name = form.add_prefix(key)

            # A widget can render several inputs, e.g. a MultiWidget renders "name_0" and "name_1".
            # The frontend collects each of them.
            for name, input_type, attrs, multiple in _rendered_inputs(form[key]):
                if _is_ignored_input(input_type, attrs):
                    continue

                if field.required:
                    data["required_fields"].append(name)

                if is_verifiable:
                    data["verifiable_fields"].append(name)

                if multiple:
                    # The frontend sends the selected options of a <select multiple> as a list, even if none is selected.
                    data["form_data"][name] = _get_list(form.data, name)
                elif name in form.data:
                    data["form_data"][name] = form.data[name]

        if self.callback_after_prepare_form_data is not None:
            data = self.callback_after_prepare_form_data(data)

        return data


def _check_configuration(*, host, uuid, public_key, private_key, verify_ssl, timeout):
    for name, value in [
        ("host", host),
        ("uuid", uuid),
        ("public_key", public_key),
        ("private_key", private_key),
    ]:
        if not isinstance(value, str) or not value:
            raise ImproperlyConfigured(
                f"The mosparo {name} is missing. Set MOSPARO_{name.upper()} or"
                f" pass mosparo_{name} to the field."
            )

    # requests also accepts the path of a CA bundle.
    if not isinstance(verify_ssl, (bool, str)):
        raise ImproperlyConfigured(
            "MOSPARO_VERIFY_SSL must be a boolean or the path of a CA bundle."
        )

    def is_seconds(value):
        return value is None or (
            isinstance(value, (int, float)) and not isinstance(value, bool)
        )

    if not (
        is_seconds(timeout)
        or (
            isinstance(timeout, tuple)
            and len(timeout) == 2
            and all(is_seconds(value) for value in timeout)
        )
    ):
        raise ImproperlyConfigured(
            "MOSPARO_TIMEOUT must be a number of seconds, a (connect, read)"
            " tuple or None."
        )


def _rendered_inputs(bound_field):
    """
    Yields the name, the input type, the attributes and whether several values are submitted for
    each input which the bound field renders, as the mosparo frontend sees them in the HTML.
    """
    widget = bound_field.field.widget
    attrs = widget.build_attrs(widget.attrs)
    if bound_field.field.disabled:
        attrs["disabled"] = True

    if isinstance(widget, (forms.MultiWidget, forms.SelectDateWidget)):
        # These render one input per subwidget, e.g. "name_0" and "name_1". Only their context
        # contains the names; other widgets don't need it, building it would e.g. load all
        # choices of a ModelChoiceField from the database.
        context = widget.get_context(bound_field.html_name, bound_field.value(), attrs)
        yield from _walk_widget_context(context["widget"])
        return

    yield (
        bound_field.html_name,
        getattr(widget, "input_type", None),
        attrs,
        getattr(widget, "allow_multiple_selected", False),
    )


def _walk_widget_context(context):
    if context.get("subwidgets"):
        for subwidget in context["subwidgets"]:
            yield from _walk_widget_context(subwidget)
        return

    input_type = context.get("type")
    if input_type is None:
        # Choice widgets (e.g. the selects of a SelectDateWidget) store the type on their options.
        for _group_name, options, _index in context.get("optgroups", ()):
            if options:
                input_type = options[0].get("type")
                break

    attrs = context["attrs"]
    yield context["name"], input_type, attrs, bool(attrs.get("multiple"))


def _is_ignored_input(input_type, attrs):
    """
    Returns True if the input must not be sent to mosparo. This has to match the inputs which the
    mosparo frontend ignores in the rendered form, otherwise the verification fails.
    """
    if input_type in SKIPPED_INPUT_TYPES or input_type in IGNORED_INPUT_TYPES:
        return True

    # Browsers don't submit disabled inputs, and the frontend skips them too.
    if attrs.get("disabled"):
        return True

    return IGNORED_FIELD_CLASS in str(attrs.get("class", "")).split()


def _get_list(form_data, name):
    # Like SelectMultiple.value_from_datadict(), form.data can be a QueryDict or a plain dict.
    if hasattr(form_data, "getlist"):
        return form_data.getlist(name)

    value = form_data.get(name, [])
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _to_type_tuple(field_types):
    for field_type in field_types:
        if not isinstance(field_type, type):
            raise ImproperlyConfigured(
                f"Field types must be field or widget classes, got {field_type!r}."
            )

    return tuple(field_types)
