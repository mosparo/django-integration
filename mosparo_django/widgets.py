import uuid

from django.forms import widgets


class MosparoWidget(widgets.Widget):
    template_name = "mosparo/box.html"

    # Set by MosparoField
    mosparo_host = None
    mosparo_uuid = None
    mosparo_public_key = None

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"].update(
            {
                "mosparo_host": self.mosparo_host,
                "mosparo_uuid": self.mosparo_uuid,
                "mosparo_public_key": self.mosparo_public_key,
            }
        )
        # The id of the bound field contains the form's prefix, so it is unique
        # also with several forms on a page. Forms with auto_id=False have none.
        context["box_id"] = (
            context["widget"]["attrs"].get("id") or f"mosparo-box-{uuid.uuid4().hex}"
        )
        return context
