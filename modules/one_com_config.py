# modules/one_com_config.py
import os
import argparse
import logging
from dotenv import load_dotenv
import requests

load_dotenv()

logger = logging.getLogger("one_com_ddns")

def parse_config(validate_required=True, force_print_help=False):
    """
    Parses configuration for the one.com DDNS script from command-line arguments,
    environment variables, and returns None as default if no value is set.

    Configuration is prioritized: command-line arguments > environment variables > None (if unset).

    Key configuration parameters:
        - username (-u, --username): one.com username (defaults to None if unset)
        - password (-p, --password): one.com password (defaults to None if unset)
        - otpkey (-o, --otpkey): one.com OTP key (defaults to None if unset)
        - domain (-d, --domain): base domain to work with (eg: example.com, NOT www.example.com)
        - subdomain(s) (-s, --subdomains): subdomains to update, should contain at least one, for base domain use ""
        - ip (-i, --ip): IP address source ('AUTO', 'ARG', or IP) (defaults to None if unset)
        - force-update (-f, --force-update): Force DNS update (defaults to None if unset)
        - ttl (-t, --ttl): TTL for DNS records (defaults to None if unset)
        - skip-confirmation (--skip-confirmation): Skip confirmation prompts (defaults to False if unset)

    Returns:
        argparse.Namespace: Object containing configuration parameters.

    Raises:
        ValueError: If validate_required is True and username, password, or domain are None
                    after parsing.
        SystemExit: If automatic IP retrieval fails when 'AUTO' is selected
                    or if no IP address is provided as a command-line argument
                    when 'ARG' is selected.
    """
    parser = argparse.ArgumentParser(description="one.com DDNS Script Configuration")

    parser.add_argument("-u", "--username", help="one.com username", default=os.environ.get("USERNAME"))
    parser.add_argument("-p", "--password", help="one.com password", default=os.environ.get("PASSWORD"))
    parser.add_argument("-o", "--otpkey", help="one.com OTPkey", default=os.environ.get("OTPKEY"))

    env_subdomains = os.environ.get("SUBDOMAINS")
    if env_subdomains is not None:
        env_subdomains = env_subdomains.split(',')

    env_addmissing = os.environ.get("ADDMISSING")
    if env_addmissing not in (None, False) and env_addmissing.casefold() != 'false':
        env_addmissing = True
    else:
        env_addmissing = False

    parser.add_argument("-d", "--domain", help="Domain to work with, no subdomains listed, ONLY example.com", default=os.environ.get("DOMAIN"))
    parser.add_argument("-s", "--subdomains", nargs="+", help="subdomains to apply IP to, for base domain, use \"\"", default=env_subdomains)
    parser.add_argument("-a", "--addmissing", action="store_true", help="add missing subdomains (defaults to False)", default=env_addmissing)
    parser.add_argument("-i", "--ip", help="IP address ('AUTO', or IP)", default=os.environ.get("IP", "AUTO"))

    env_force = os.environ.get("FORCE_DNS_UPDATE", False)
    env_detect_ip_change = os.environ.get('CHECK_IP_CHANGE', False)
    if env_detect_ip_change not in (None, False) and env_detect_ip_change.casefold() != 'false':
        env_detect_ip_change = True
        env_force = False
    else:
        env_detect_ip_change = False

    parser.add_argument("-c", "--ipchange", action="store_true", help="Check if the IP has changed before runnning script, defaults to False", default=env_detect_ip_change)
    parser.add_argument("-n", "--filename", help="Path to file containing IP since last run, defaults to 'lastip.txt'", default=os.environ.get("LAST_IP_FILE", "lastip.txt"))

    if env_force not in (None, False) and env_force.casefold() != 'false':
        env_force = True
    else:
        env_force = False

    parser.add_argument("-f", "--force-update", action="store_true", help="Force DNS update (skip IP check), will always be False if ipchange is True", default=env_force)
    parser.add_argument("-t", "--ttl", type=int, help="TTL value for DNS records", default=os.environ.get("TTL"))
    parser.add_argument("-y", "--skip-confirmation", action="store_true", help="Skip confirmation prompts", default=os.environ.get("SKIP_CONFIRMATION"))

    if force_print_help:
        parser.print_help()
        return

    args = parser.parse_args()

    # Basic validation (ONLY IF validate_required is True)
    if validate_required:
        if not args.username:
            raise ValueError("Username is required (command-line or USERNAME env var)")
        if not args.password:
            raise ValueError("Password is required (command-line or PASSWORD env var)")
        if not args.domain:
            raise ValueError("Domain is required (command-line or DOMAIN env var)")
        if not args.subdomains:
            raise ValueError("Subdomains are required (command-line or SUBDOMAINS env var)")

    # Handle IP address retrieval
    if args.ip == "AUTO":
        try:
            args.ip = requests.get("https://api.ipify.org/", timeout=10).text
        except requests.ConnectionError as e:
            logger.error("Failed to get IP Address from ipify")
            raise SystemExit("Failed to get IP Address from ipify") from e
        logger.info("Detected external IP: %s", args.ip)

    return args