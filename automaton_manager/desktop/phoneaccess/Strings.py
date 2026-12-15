"""Every text of the phone access wizard and its window panel, in one place. The S-numbered ones were reviewed; the
N-numbered ones are new and may still change."""

from __future__ import annotations

TITLE = "Phone access"
MENU_ENTRY = "Phone access wizard"
TOOLBAR_BUTTON = "Set phone access"

BACK = "Back"
CANCEL = "Cancel"
NEXT = "Next"
TRY_AGAIN = "Try again"
CHECK_AGAIN = "Check again"
SKIP = "Skip"
DONE = "Done"

INTRO_HEADING = "Open the dashboard on your phone"
INTRO_TEXT = ("Use the dashboard from any phone, tablet or PC on your home network, install it as an app and get "
              "notifications.")

WHERE_HEADING = "Where does the manager run?"
WHERE_THIS_PC = "On this PC"
WHERE_OTHER = "On another device"
WHERE_OTHER_SUB = "A Raspberry Pi or similar"
WHERE_LEAVES_SERVER = "This PC will stop using the server at {host}."
LOCAL_SERVER_FAILED = "The local server did not start. The log says why."
LOCAL_SERVER_DOWN = "The local server is not running. Start it and try again."

HAS_ADDRESS_HEADING = "Does it have an https address?"
HAS_ADDRESS_YES = "Yes"
HAS_ADDRESS_YES_SUB = ""
HAS_ADDRESS_NO = "No"
HAS_ADDRESS_NO_SUB = ""

ADDRESS_HEADING = "Type the address"
ADDRESS_PLACEHOLDER = "https://manager.example.com"
ADDRESS_NOT_HTTPS = "It has to be an https address."
CHECK_ANSWERS = "It answers"
CHECK_CERTIFICATE = "Its certificate is valid"
CHECK_SAME_SERVER = "It is this server"
CHECK_LIVE_UPDATES = "Live updates get through"
FAIL_ANSWERS = "{host} did not answer."
FAIL_CERTIFICATE = "Its certificate is not valid: {reason}."
FAIL_SAME_SERVER = "{host} answers, but it is a different server."
FAIL_LIVE_UPDATES = "Live updates do not get through. Turn on WebSocket support in the proxy."

SERVICE_INTRO = "You need a free account with a DNS service. It takes about 5 minutes."
SERVICE_PRIVATE = ("Only devices on your home network can reach it and will not be accessible from the internet.")
SERVICE_PUBLIC = "It will be reachable from the internet, like the server already is."
SERVICE_HEADING = "Pick a service"
SERVICE_SUPPORTED = "Supported free services. (We recommend myaddr)"
SERVICE_DUCKDNS_SUB = "Sign in with Google, GitHub, Reddit or X"
SERVICE_EMAIL_SUB = "Sign up with an email"
SERVICE_NO_SIGNUP_SUB = "No sign up required"

CREDENTIALS_HEADING = "Set up {service}"
CREDENTIALS_OPEN_SITE = "Open {site} and sign in or create an account."
DUCKDNS_STEP_NAME = 'Type a name under "sub domain" and click "add domain".'
DUCKDNS_STEP_TOKEN = "Copy the token shown at the top of the page and paste it below."
DYNU_STEP_ADD = "Go to {controlPanel} > {ddnsServices} and click Add."
DYNU_STEP_OPTION = 'Under "Option 1", type a name, pick one of their free domains and click Add.'
DYNU_STEP_ADDRESS = "Type the full address below, both parts together, like myname.freeddns.org."
DYNU_STEP_KEY = "Go to {controlPanel} > {apiCredentials}, click the eye on the API Key row and copy the key."
# the link texts of the Dynu steps
DYNU_CONTROL_PANEL = "Control Panel"
DYNU_ADDRESS_EXAMPLE = "myname.freeddns.org"
DYNU_DDNS_SERVICES = "DDNS Services"
DYNU_API_CREDENTIALS = "API Credentials"
MYADDR_STEP_OPEN = 'Open {site}, type a name and click "Claim".'
MYADDR_STEP_KEY = ("Copy the key it gives you and paste it below. Keep it somewhere safe too: it is the only way "
                   "to update the name.")
FIELD_ADDRESS = "Address"
FIELD_TOKEN = "Token"
FIELD_API_KEY = "API key"
FIELD_KEY = "Key"
FIELD_PASTE = "Paste it here"

SETUP_HEADING = "Setting it up"
ROW_ACCOUNT = "Check the {service} account"
ROW_ADDRESS_LOCAL = "Point {name} at this PC ({ip})"
ROW_ADDRESS_REMOTE = "Point {name} at the server ({ip})"
# the name before a service that learns it from the key (myaddr) has reported it
ROW_NAME_PENDING = "your name"
ROW_CERTIFICATE = "Get a certificate from Let's Encrypt"
ROW_CERTIFICATE_WAIT = "This can take a couple of minutes."
ROW_SERVER = "Start the secure server"
ROW_NETWORK = "Check that your network finds the name"
FAIL_TOKEN = "{service} did not accept the {token}. Copy it again from {site}."
FAIL_NAME = "{name} is not in this account. Check the name."
FAIL_PROVIDER_LOCAL = "Could not reach {service}. Check this PC's internet connection."
FAIL_PROVIDER_REMOTE = "Could not reach {service}. Check the server's internet connection."
FAIL_PROVIDER_ERROR = "{service} answered with an error. Try again in a few minutes."
FAIL_ACME ="Let's Encrypt could not check the name. Try again in a few minutes."
FAIL_PORTS = "Ports 443 and 8443 are both taken by other programs."
NOTE_PORT_8443 = "Port 443 is taken by another program, so it uses 8443."

PORT_HEADING = "The server's port is closed"
PORT_TEXT = ("The server is ready, but port {port} cannot be reached. Add {port}:{port} to the container's ports, "
             "restart it and check again.")

ROUTER_HEADING = "Your router is blocking the name"
ROUTER_TEXT = "Many routers block names that point inside the home network. Yours needs an exception for {name}."
ROUTER_FIX = 'In the router\'s settings, look for "DNS rebind protection" and add {domain} to its exceptions.'
ROUTER_SEARCH = "Search how to do it"
ROUTER_SEARCH_QUERY = "router DNS rebind protection add exception {domain}"

PHONE_HEADING = "Connect"
PHONE_TEXT = "Connect your phone to the same network as this PC and scan the code."
PHONE_TEXT_REMOTE = "Connect your phone to the same network as the server and scan the code."
PHONE_WAITING = "Waiting for your phone..."
PHONE_CONNECTED = "Your phone is connected."
PHONE_INSTALL = "Install it as an app"
PHONE_ANDROID = 'Android, in Chrome: open the menu and tap "Install app".'
PHONE_IPHONE = 'iPhone, in Safari: tap Share, then "Add to Home Screen".'
PHONE_BELL = "Then tap the bell in the dashboard to turn notifications on."

SUMMARY_ADDRESS = "Address: {url}"
SUMMARY_CHANGE = "Change"
SUMMARY_CLOSE = "Close"

CERT_RENEWS = "The certificate will renew on {date}"
CERT_RENEW_FAILED = "The certificate could not be renewed. It expires on {date}."
TURN_OFF = "Turn off"
AVAILABLE = "Available"
NOT_AVAILABLE = "Not available"
