import uuid

from django.forms import widgets


class MosparoWidget(widgets.Widget):
    template_name = "mosparo/box.html"

    # Set by MosparoField
    mosparo_host = None
    mosparo_uuid = None
    mosparo_public_key = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.uuid = uuid.uuid4().hex

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context.update(
            {
                "widget_uuid": self.uuid,
                "mosparo_host": self.mosparo_host,
                "mosparo_uuid": self.mosparo_uuid,
                "mosparo_public_key": self.mosparo_public_key,
            }
        )
        return context
