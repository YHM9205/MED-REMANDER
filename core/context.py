def get_context(request):
    age = None
    if request.user.is_authenticated and hasattr(request.user, 'profile'):
        age = request.user.profile.age
    return {'big_ui': age is not None and age >= 60}
