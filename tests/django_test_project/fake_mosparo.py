"""
A fake mosparo installation for the end-to-end tests.

It serves the real mosparo frontend and remembers the fields which the frontend
collects. Like mosparo, it only accepts the verification of a submission if the
backend sends exactly the same fields with the same values.
"""

import json
import uuid
from pathlib import Path

from django.http import JsonResponse
from django.urls import path
from django.views.static import serve
from mosparo_api_client import RequestHelper

BUILD = Path(__file__).parent.parent / "e2e" / "mosparo" / "build"

PUBLIC_KEY = "public_key"
PRIVATE_KEY = "private_key"

# submitToken -> the form data collected by the frontend
submissions = {}
# The form data of the last verification, to explain failures
verifications = []


def request_submit_token(request):
    submit_token = uuid.uuid4().hex
    submissions[submit_token] = None
    return JsonResponse({"submitToken": submit_token, "messages": {}})


def check_form_data(request):
    submit_token = request.POST["submitToken"]
    submissions[submit_token] = json.loads(request.POST["formData"])
    return JsonResponse({"valid": True, "validationToken": f"v-{submit_token}"})


def verify(request):
    body = json.loads(request.body)
    submit_token = body["submitToken"]
    collected = submissions.pop(submit_token, None)
    if collected is None:
        return JsonResponse({"error": True, "errorMessage": "Unknown submission."})

    helper = RequestHelper(PUBLIC_KEY, PRIVATE_KEY)
    expected = helper.prepare_form_data(
        {field["name"]: field["value"] for field in collected["fields"]}
    )
    sent = body["formData"]
    verifications.append({"expected": expected, "sent": sent})

    valid = sent == expected and body["validationSignature"] == helper.create_hmac_hash(
        f"v-{submit_token}"
    )
    response = {
        "valid": valid,
        "verifiedFields": {
            name: "valid" if sent.get(name) == value else "invalid"
            for name, value in expected.items()
        },
        "issues": [],
    }
    if valid:
        response["verificationSignature"] = helper.create_hmac_hash(
            body["validationSignature"] + body["formSignature"]
        )
    return JsonResponse(response)


urlpatterns = [
    path("build/<path:path>", serve, {"document_root": BUILD}),
    # The project's stylesheet, loaded with the option loadCssResource
    path(
        "resources/<str:uuid>.css",
        lambda request, uuid: serve(request, "mosparo-frontend.css", BUILD),
    ),
    path("api/v1/frontend/request-submit-token", request_submit_token),
    path("api/v1/frontend/check-form-data", check_form_data),
    path("api/v1/verification/verify", verify),
]
