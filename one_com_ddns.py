'''
    ##################################
    ##                              ##
    ##    one.com DDNS Script       ##
    ##                              ##
    ##################################
    | Version      | 2.5             |
    +--------------+-----------------+
    | Last Updated | 2025-08-02      |
    +--------------+-----------------+

    +----------------+-------------------------+
    | Initial Author | Lugico <main@lugico.de> |
    +----------------+-------------------------+
    | Contributor    | Vigge                   |
    +----------------+-------------------------+
    | Contributor    | 0rsted                  |
    +----------------+-------------------------+


    Note:
        This script is not very fail proof.
        Very few possible exceptions are handled, something as simple
        as a missing internet connection will make the script behave
        unexpectedly. Use with caution.

        If you have any problems or suggestions, please open an issue
        on github or send me an email (main@lugico.de)
'''

from modules.one_com_config import parse_config
import modules.one_com_api as one_com_api
import modules.logger as logger_module
from modules.update_utils import change_ip, _confirm_proceed

logger = logger_module.setup_logging()  # Setup logging

# #################################
# ##                             ##
# ##    HARDCODED VALUES         ##
# ##                             ##
# #################################
# If you wish to hardcode values below and disable cli/env parsing set validate_required=False
try:
    settings = parse_config(validate_required=True)
except Exception as e:
    logger.error("Error in configuration: %s\n", e)
    parse_config(False, True)
    exit(1)

# ONE.COM LOGIN
USERNAME = settings.username
PASSWORD = settings.password
OTPKEY = settings.otpkey

# YOUR DOMAIN (NOT www.example.com, www2.example.com)
DOMAIN = settings.domain
SUBDOMAINS = settings.subdomains
ADDMISSING = settings.addmissing

# YOUR IP ADDRESS. DEFAULTS TO RESOLVING VIA ipify.org, set to 'ARG' to take from script argument
IP = settings.ip

CHECK_IP_CHANGE = settings.ipchange
IPFILE = settings.filename
if CHECK_IP_CHANGE:
    try:
        ipFile = open(IPFILE, "rt", encoding="ASCII")
        savedIp = ipFile.read()
        ipFile.close()
        if savedIp == IP:
            logger.info("IP hasn't changed since last run, exiting")
            exit(0)
        else:
            ipFile = open(IPFILE, "wt", encoding="ASCII")
            ipFile.write(IP)
            ipFile.close()
    except FileNotFoundError:
        ipFile = open(IPFILE, "wt", encoding="ASCII")
        ipFile.write(IP)
        ipFile.close()

# FORCE UPDATE DNS RECORD
FORCE_UPDATE = settings.force_update

# TTL VALUE FOR DNS RECORD
TTL = settings.ttl

# SKIP CONFIRMATION
SKIP_CONFIRMATION = settings.skip_confirmation

# Create login session - Session is created only once outside the domain loop
s = one_com_api.login_session(USERNAME, PASSWORD, OTPKEY)


# loop through list of domains
logger.info("Processing domain: %s", DOMAIN)
one_com_api.select_admin_domain(s, DOMAIN)
records = one_com_api.get_custom_records(s, DOMAIN)
arecords = list(filter(lambda r: r['attributes']['type'] == 'A', records))
logger.info("Attempting to get current DNS IP for: %s", DOMAIN)
logger.info('Found %s A-records', len(arecords))

# update_records = list(filter(lambda r: r['attributes']['prefix'] in SUBDOMAINS, arecords))
for subdomain in SUBDOMAINS:
    original = next((r for r in arecords if r['attributes']['prefix'] == subdomain), None)
    if original is None and not ADDMISSING:
        logger.info('Subdomain: %s does not exist, and ADDMISSING is not set, skipping', subdomain)
        continue
    if original is not None:
        logger.info("Current DNS IP for %s: %s, TTL: %s", subdomain + "." + DOMAIN, original['attributes']['content'] if "attributes" in original and "content" in original['attributes'] else "none", original['attributes']['ttl'] if "attributes" in original and "ttl" in original['attributes'] else "none")
        if "attributes" in original and "content" in original['attributes'] and original['attributes']['content'] == IP and not FORCE_UPDATE:
            logger.info("IP Address hasn't changed for %s. Aborting update for this domain.", subdomain + "." + DOMAIN)
            continue
    update = {
        "type": "dns_service_records",
        "id": original['id'] if original is not None and "id" in original else None,
        "attributes": {
            "type": "A",
            "prefix": subdomain if subdomain != '""' else "",
            "ttl": original['attributes']['ttl'] if original is not None and  "attributes" in original and "ttl" in original['attributes'] else settings.ttl if "ttl" in settings and settings.ttl is not None else 3600,
            "content": IP,
        }
    }
    logger.info('Ready to update subdomain %s on %s to ip %s with ttl %s', subdomain, DOMAIN, IP, update['attributes']['ttl'])
    if SKIP_CONFIRMATION or _confirm_proceed("Do you want to proceed? (y/n): "):
        change_ip(s, update, DOMAIN)
    else:
        logger.info("Update for subdomain %s on %s cancelled.", subdomain, DOMAIN)

logger.info("DDNS update process completed.")
