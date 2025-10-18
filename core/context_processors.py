from typing import Dict


def user_display(request) -> Dict[str, str]:
    """Provide a 'username' to all templates from session or Facebook profile."""
    name = None
    # Registered user stored in session as 'user'
    if request.session.get('user'):
        name = request.session.get('user')
    # Facebook profile may be stored as dict with 'name'
    fb_profile = request.session.get('fb_profile')
    if not name and isinstance(fb_profile, dict):
        name = fb_profile.get('name')
    return {"username": name}


