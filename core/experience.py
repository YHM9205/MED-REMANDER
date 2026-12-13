def get_experience(age):
    if age is not None and age < 18:
        return {"mode": "young", "big_ui": False, "voice": False, "game": True}
    if age is not None and age >= 60:
        return {"mode": "senior", "big_ui": True, "voice": True, "game": False}
    return {"mode": "adult", "big_ui": False, "voice": False, "game": False}