import base64
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def firebase_identity(token, api_key, project_id):
    # Firebase validates the ID token and returns its owner for this project's API key.
    request = Request(
        'https://identitytoolkit.googleapis.com/v1/accounts:lookup?' + urlencode({'key': api_key}),
        data=json.dumps({'idToken': token}).encode(),
        headers={'Content-Type': 'application/json'}
    )
    with urlopen(request, timeout=8) as response:
        account = json.load(response)['users'][0]
    # Check the project and subject after Firebase has validated the token.
    encoded = token.split('.')[1]
    claims = json.loads(base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4)))
    issuer = f'https://securetoken.google.com/{project_id}'
    if (claims.get('aud') != project_id or claims.get('iss') != issuer
            or claims.get('sub') != account.get('localId')):
        raise ValueError('This sign-in belongs to a different Firebase project.')
    if account.get('disabled') or not account.get('emailVerified'):
        raise ValueError('Verify your email before signing in.')
    if not account.get('localId') or not account.get('email'):
        raise ValueError('The sign-in account is missing required information.')
    name = (account.get('displayName') or account['email'].split('@')[0])[:100]
    return f"firebase:{project_id}:{account['localId']}", name, account['email']
