"""Log in with Google (OpenID Connect).

Google tells us two things only: a fixed id for the person and their email.
We never see their Google password and never ask for anything else.
"""
import base64
import hashlib
import hmac
import logging
import os
import secrets
import time
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
VALID_SECONDS = 10 * 60


def is_ready():
    return bool(os.environ.get('GOOGLE_CLIENT_ID') and os.environ.get('GOOGLE_CLIENT_SECRET'))


def start_url(request, redirect_uri):
    """Remember three random values in the session, and give the Google address to go to."""
    state, nonce, verifier = (secrets.token_urlsafe(32) for _i in range(3))
    request.session['google'] = {
        'state': state, 'nonce': nonce, 'verifier': verifier, 'time': int(time.time()),
        'user': request.user.pk,
    }
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    return AUTH_URL + '?' + urlencode({
        'client_id': os.environ['GOOGLE_CLIENT_ID'],
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email',
        'state': state,
        'nonce': nonce,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
        'prompt': 'select_account',
    })


def finish(request, redirect_uri):
    """Check Google's answer. Returns {'sub': ..., 'email': ...}, or None if anything is wrong."""
    saved = request.session.pop('google', None)
    state = request.GET.get('state', '')
    code = request.GET.get('code', '')
    if not saved or not code or not hmac.compare_digest(saved['state'].encode(), state.encode()):
        return None
    if time.time() - saved['time'] > VALID_SECONDS or saved['user'] != request.user.pk:
        return None
    try:
        claims = exchange(code, saved['verifier'], redirect_uri)
    except Exception as error:
        logger.warning('Google login failed: %s', type(error).__name__)
        return None
    if not hmac.compare_digest(str(claims.get('nonce', '')).encode(), saved['nonce'].encode()):
        return None
    if claims.get('email_verified') is not True or not claims.get('sub') or not claims.get('email'):
        return None
    return {'sub': claims['sub'], 'email': claims['email']}


def exchange(code, verifier, redirect_uri):
    import requests
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    client_id = os.environ['GOOGLE_CLIENT_ID']
    answer = requests.post(TOKEN_URL, timeout=10, data={
        'code': code,
        'client_id': client_id,
        'client_secret': os.environ['GOOGLE_CLIENT_SECRET'],
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code',
        'code_verifier': verifier,
    })
    answer.raise_for_status()
    # Checks Google's signature, the expiry date, and that the token was made for this site
    return id_token.verify_oauth2_token(answer.json()['id_token'], Request(), client_id, clock_skew_in_seconds=10)
