# modules/update_utils.py
import sys
import logging
from .one_com_api import find_id_by_subdomain, change_ip

logger = logging.getLogger("one_com_ddns")

def _confirm_proceed(prompt: str) -> bool:
    """
    Prompt for confirmation unless running in a non-interactive shell.
    """
    if not sys.stdin.isatty():
        logger.info("Non-interactive shell detected; proceeding without user confirmation.")
        return True
    response = input(prompt)
    return response.strip().lower() == 'y'

def update_domain(s, domain, records, ip, ttl, current_dns_ip=None, skip_confirmation=False):
    """
    Updates the DNS record for a given domain, handling confirmation and logging.
    """
    record_obj = find_id_by_subdomain(records, domain)
    if record_obj is None:
        logger.error("Record '%s' could not be found.", domain)
        return

    if current_dns_ip:
        logger.warning("Changing IP for %s from %s to %s with TTL %s.", domain, current_dns_ip, ip, ttl)
    else:
        logger.info("Changing IP for %s to %s with TTL %s.", domain, ip, ttl)

    if skip_confirmation or _confirm_proceed("Do you want to proceed? (y/n): "):
        change_ip(s, record_obj, domain, ip, ttl)
    else:
        logger.info("Update for %s cancelled.", domain)
