"""Helper."""
import base64
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

env = os.environ.get


def _post(url, user, password, data):
    token = base64.b64encode(f'{user}:{password}'.encode()).decode()
    urlopen(Request(url, urlencode(data).encode(), {'Authorization': f'Basic {token}'}), timeout=10).close()


def twilio(agent, customer):
    sid = env('TWILIO_SID', '')
    _post(f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json', sid, env('TWILIO_TOKEN', ''),
          {'To': f'+91{agent}', 'From': env('TWILIO_NUMBER', ''),
           'Twiml': f'<Response><Dial>+91{escape(customer)}</Dial></Response>'})


def exotel(agent, customer):
    sid = env('EXOTEL_SID', '')
    _post(f'https://{env("EXOTEL_HOST", "api.exotel.com")}/v1/Accounts/{sid}/Calls/connect.json',
          env('EXOTEL_KEY', ''), env('EXOTEL_TOKEN', ''),
          {'From': agent, 'To': customer, 'CallerId': env('EXOTEL_CALLER_ID', '')})


PROVIDERS = {'twilio': twilio, 'exotel': exotel}


def provider():
    return PROVIDERS.get(env('TELEPHONY_PROVIDER', ''))
