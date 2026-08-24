"""
Regression test for GH issue #2 (bgdnlp/pyzlack):

    UnboundLocalError: local variable 'status' referenced before assignment

`enrich_message()` only assigns the local variable `status` while
processing a `Trigger_status:: ...` line in the alert body. Zabbix (at
least in some versions/templates, as reported in #2) can send an alert
body that omits that tag entirely, in which case `status` is read later
in the function (`if status == 'OK': ...`) without ever having been
assigned, crashing the whole script -- exactly like the pre-existing
`nseverity`, `severity`, and `trigger_name` locals would if they weren't
already initialized with defaults before the parsing loop.

`pyzlack` has no package structure (single script, no .py extension,
no existing test suite), so this loads it directly via importlib from
its file path.
"""

import importlib.util
from importlib.machinery import SourceFileLoader
import os

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPT_PATH = os.path.join(_HERE, "..", "pyzlack")

# The script has no .py extension, so spec_from_file_location needs an
# explicit loader to recognize it as Python source.
_loader = SourceFileLoader("pyzlack_script", _SCRIPT_PATH)
_spec = importlib.util.spec_from_loader("pyzlack_script", _loader)
pyzlack_script = importlib.util.module_from_spec(_spec)
_loader.exec_module(pyzlack_script)


def test_enrich_message_without_trigger_status_tag_does_not_raise():
    """Body with no Trigger_status:: line must not crash enrich_message()."""
    subject = "PROBLEM: High CPU load"
    body = (
        "Trigger_name:: High CPU load\n"
        "Trigger_severity:: Average\n"
        "Trigger_nseverity:: 2\n"
        # No Trigger_status:: line, matching the report in #2.
    )

    # Must not raise UnboundLocalError.
    attach = pyzlack_script.enrich_message(subject, body)

    assert attach["title"] == "[AVERAGE] High CPU load"
    # subject doesn't start with "OK:", nseverity is 2 -> warning color.
    assert attach["color"] == "warning"


def test_enrich_message_with_trigger_status_ok_still_works():
    """Sanity check: existing behavior with Trigger_status:: OK is unchanged."""
    subject = "OK: High CPU load"
    body = (
        "Trigger_name:: High CPU load\n"
        "Trigger_severity:: Average\n"
        "Trigger_status:: OK\n"
    )

    attach = pyzlack_script.enrich_message(subject, body)

    assert attach["title"] == "[RECOVERY] High CPU load"
    assert attach["color"] == "good"


@pytest.mark.parametrize("subject", ["PROBLEM: disk full", "OK: disk full"])
def test_enrich_message_empty_body_does_not_raise(subject):
    """An empty body (no tags at all) must not crash enrich_message()."""
    attach = pyzlack_script.enrich_message(subject, "")
    assert "title" not in attach  # no trigger_name/severity set
