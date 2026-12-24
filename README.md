# Caller CRM

Shows who is calling in a popup.

## Run (Windows, Python 3.12+)
1. Double-click `start.bat`.
2. Create a login: `myvenv\Scripts\python manage.py createsuperuser`
3. Open http://127.0.0.1:8000

## Test without a SIM
Log in as admin, type a number in "Test an incoming call" on the dashboard and press Call.

## Real calls (Android phone with SIM + MacroDroid)
Phone and PC on the same Wi-Fi. Trigger "Call Incoming", action HTTP GET:
`http://PC_IP:8000/api/call/?key=KEY&agent=NAME&direction=in&phone={call_number}`
Save the response to a variable and show it in a dialog. KEY is in `api_key.txt`.

## Extras
- Sample data: `python manage.py demo_data` (remove with `--clear`)
- Webhooks: `/api/webhook/<incoming|status|end|recording|missed>/?key=KEY`
- Click to call: set `TELEPHONY_PROVIDER` to `exotel` or `twilio` plus that provider's keys
- Tests: `python manage.py test`

## Users
Only the admin creates accounts: log in as admin and open Users.
