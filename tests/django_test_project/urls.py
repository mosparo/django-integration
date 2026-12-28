from django import forms
from django.http import HttpResponse
from django.urls import include, path

from mosparo_django.fields import MosparoField

from . import fake_mosparo


def contact_form_class(request, **mosparo_kwargs):
    mosparo_kwargs.setdefault("mosparo_host", request.build_absolute_uri("/mosparo"))

    class ContactForm(forms.Form):
        name = forms.CharField()
        email = forms.EmailField()
        website = forms.URLField(required=False, assume_scheme="https")
        message = forms.CharField(widget=forms.Textarea)
        password = forms.CharField(widget=forms.PasswordInput, required=False)
        topic = forms.ChoiceField(choices=[("a", "A"), ("b", "B")])
        tags = forms.MultipleChoiceField(
            choices=[("x", "X"), ("y", "Y"), ("z", "Z")], required=False
        )
        size = forms.ChoiceField(
            choices=[("s", "S"), ("m", "M")], widget=forms.RadioSelect
        )
        newsletter = forms.BooleanField(required=False)
        reply = forms.NullBooleanField()
        appointment = forms.SplitDateTimeField(required=False)
        birthday = forms.DateField(widget=forms.SelectDateWidget, required=False)
        source = forms.CharField(widget=forms.HiddenInput, initial="web")
        customer = forms.CharField(disabled=True, initial="ACME", required=False)
        internal = forms.CharField(
            required=False,
            widget=forms.TextInput(attrs={"class": "mosparo__ignored-field"}),
        )
        # The page adds the mosparo__ignored-field class with JavaScript
        nickname = forms.CharField(required=False)
        mosparo = MosparoField(**mosparo_kwargs)

    return ContactForm


PAGE = """<!doctype html>
<html><head><title>mosparo</title></head><body>
{forms}
<script>
  for (const el of document.querySelectorAll("[name$=nickname]")) {{
    el.classList.add("mosparo__ignored-field")
  }}
</script>
</body></html>"""


def render(*forms):
    # The hidden prefix input tells the view which form was submitted, the
    # frontend ignores hidden inputs.
    return HttpResponse(
        PAGE.format(
            forms="".join(
                f'<form method="post">'
                f'<input type="hidden" name="prefix" value="{form.prefix or ""}">'
                f'{form}<button type="submit">Send</button></form>'
                for form in forms
            )
        )
    )


def contact(request):
    form_class = contact_form_class(
        request, ignored_fields=request.GET.getlist("ignored") or None
    )

    if request.method == "POST":
        form = form_class(request.POST, prefix=request.POST["prefix"] or None)
        if form.is_valid():
            return HttpResponse(f'<p id="result">valid {form.prefix or ""}</p>')
        return render(form)

    return render(
        *(
            form_class(prefix=prefix)
            for prefix in request.GET.getlist("prefix") or [None]
        )
    )


def unreachable(request):
    form_class = contact_form_class(
        request, mosparo_host=request.build_absolute_uri("/unreachable-mosparo")
    )
    return render(form_class())


urlpatterns = [
    path("mosparo/", include(fake_mosparo)),
    path("contact/", contact),
    path("unreachable/", unreachable),
]
