from django.conf import settings
from django.utils import translation


class LangueMiddleware:
    """العربية هي الأولى. Français غير إلا اختارها المستخدم بالزر."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        langue = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, settings.LANGUAGE_CODE)
        if langue not in dict(settings.LANGUAGES):
            langue = settings.LANGUAGE_CODE
        translation.activate(langue)
        request.LANGUAGE_CODE = langue
        reponse = self.get_response(request)
        translation.deactivate()
        return reponse
