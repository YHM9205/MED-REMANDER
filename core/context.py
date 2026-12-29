from django.urls import reverse

from .google_login import is_ready
from .models import Profile

# Pages that must stay readable before saying yes
NO_ASKING = ('privacy', 'terms', 'cookies', 'agree', 'delete-account')


def get_context(request):
    profile = None
    if request.user.is_authenticated:
        profile = Profile.objects.defer('avatar_data').filter(user=request.user).first()
    age = profile.age if profile else None
    consent_form = None
    if request.user.is_authenticated and not (profile and profile.agreed_at):
        if request.path not in [reverse(name) for name in NO_ASKING]:
            from .forms import ConsentForm
            consent_form = ConsentForm(auto_id='consent_%s')
    return {
        'big_ui': age is not None and age >= 60,
        'consent_form': consent_form,
        'google_ready': is_ready(),
    }
