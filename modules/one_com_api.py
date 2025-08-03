# modules/one_com_api.py
from html.parser import HTMLParser
import json
import logging
import time #pylint: disable=unused-import # required for TOTP
import requests
import tldextract
import pyotp

logger = logging.getLogger("one_com_ddns")

class FormFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.actions = []

    def handle_starttag(self, tag, attrs):
        if tag == 'form':
            tagIsRight = False
            for attribute in attrs:
                if attribute[0] == 'id' and attribute[1] in ("kc-form-login", "kc-otp-login-form"):
                    tagIsRight = True
            if tagIsRight:
                for attribute in attrs:
                    if attribute[0] == 'action':
                        self.actions.append(attribute[1].replace('&amp;', '&'))

def find_form_action(html):
    forms = FormFinder()
    forms.reset()
    forms.feed(html)
    forms.close()
    for action in forms.actions:
        if "https://account.one.com/auth/realms/" in action:
            return action
    return ""


def login_session(username, password, otpkey):
    session = requests.session()
    redirect_url = "https://www.one.com/admin/"
    try:
        r = session.get(redirect_url, timeout=10)
    except requests.ConnectionError as e:
        logger.error("Connection to one.com failed.")
        raise SystemExit('Connection to one.com failed.') from e

    post_url = find_form_action(r.text)
    if not post_url:
        logger.error("did not find any forms with correct action url")
        exit(1)

    login_data = {'username': username, 'password': password, 'credentialId': ''}
    response = session.post(post_url, data=login_data)
    if "Invalid username or password." in response.text:
        logger.error("Invalid credentials. Exiting")
        exit(1)
    elif "Approve with your mobile" in response.text:
        logger.info("2fa active")
        if not otpkey:
            logger.error('No OTPkey defined but 2fa is active, closing')
            exit(1)
        post_url = find_form_action(response.text)
        if not post_url:
            logger.error("did not find any forms with correct action url")
            exit(1)

        totp = pyotp.TOTP(otpkey)
        otp_data = { 'otp': totp.now() }
        response = session.post(post_url, data=otp_data)
        if not "/admin/frontpage.do" in response.text:
            responsefile = open('response.txt', "wt", encoding='utf8')
            responsefile.writelines(f'code: {response.status_code}\n')
            responsefile.write(response.text)
            responsefile.close()
            logger.error("Not the response we expected, exiting")
            exit(1)

    logger.info("Login successful.")
    return session

def select_admin_domain(session, domain):
    request_str = f"https://www.one.com/admin/select-admin-domain.do?domain={domain}"
    session.get(request_str)

def get_custom_records(session, domain):
    extracted = tldextract.extract(domain)
    primary_domain = f"{extracted.domain}.{extracted.suffix}"
    logger.info("Getting Records for primary domain: %s (Requesting for: %s)", primary_domain, domain)
    dns_url = f"https://www.one.com/admin/api/domains/{primary_domain}/dns/custom_records"
    try:
        response = session.get(dns_url)
        response.raise_for_status()
        get_res = response.text
        if not get_res:
            raise ValueError("Empty response from API")
        data = json.loads(get_res)
        records = data["result"]["data"]
        # Validate that the records are in the expected list format.
        if not isinstance(records, list):
            raise TypeError("DNS records are not in the expected list format")
        return records
    except requests.exceptions.RequestException as e:
        logger.error("Error fetching DNS records for domain: %s. HTTP Status Code: %s", domain, e.response.status_code if e.response else 'N/A')
        raise SystemExit(f"Failed to get DNS records for domain {domain}: {e}") from e
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
        logger.error("Error parsing JSON response for domain: %s. Response text was: %s", domain, get_res)
        raise SystemExit(f"Failed to parse DNS records JSON for domain {domain}: {e}") from e


def find_id_by_subdomain(records, subdomain):
    extracted_subdomain = tldextract.extract(subdomain).subdomain
    logger.info("searching domain prefix for: '%s'", extracted_subdomain)
    for obj in records:
        if obj["attributes"]["prefix"] == extracted_subdomain:
            logger.info("Found Domain Prefix '%s': %s", extracted_subdomain, obj['id'])
            return obj
    return None

def change_ip(session, record, domain):
    record_id = record["id"]
    subdomain = record['attributes']['prefix']
    ip = record['attributes']['content']
    logger.info(
        "Changing IP on record for subdomain '%s' - ID '%s' TO NEW IP '%s' on primary domain '%s'",
        subdomain, record_id, ip, domain
        )
    dns_url = f"https://www.one.com/admin/api/domains/{domain}/dns/custom_records"
    action = session.post
    if record_id is not None:
        dns_url = f"{dns_url}/{record_id}"
        action = session.patch
    send_headers = {'Content-Type': 'application/json'}
    try:
        response = action(dns_url, data=json.dumps(record), headers=send_headers)
        response.raise_for_status()
        logger.info("Sent Change IP Request")
    except requests.exceptions.RequestException as e:
        logger.error("Error updating IP for record with subdomain '%s': %s", subdomain, e)
        status_code = e.response.status_code if e.response else 'N/A'
        logger.error("HTTP Status Code: %s", status_code)
        raise SystemExit(f"Failed to update IP for record with subdomain {subdomain}: {e}") from e