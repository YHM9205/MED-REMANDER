from django.template import context

from .experience import get_experience

def get_context(request):
    age= None
    if request.user.is_authenticated and hasattr(request.user, 'profile'):
        age = request.user.profile.age
    experience = get_experience(age)
    return {
        'experience': experience,
        'big_ui': experience['big_ui'],
        'voice': experience['voice'],
        'game': experience['game'],
    }