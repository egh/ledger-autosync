# Copyright (c) 2027 ledger-autosync contributors
#
# This file is part of ledger-autosync
#
# ledger-autosync is free software: you can redistribute it and/or
# modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.

"""Look up OFX institution profiles without ofxhome.com (via ofxtools fi.cfg)."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class InstitutionProfile:
    key: str
    display_name: str
    url: str | None
    org: str | None
    fid: str | None
    bankid: str | None
    brokerid: str | None


def default_fi_cfg_path() -> Path | None:
    try:
        from ofxtools import config as ofxconfig
    except ImportError:
        return None
    return Path(ofxconfig.CONFIGDIR) / "fi.cfg"


def _load_parser(fi_cfg_path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None)
    with open(fi_cfg_path) as f:
        parser.read_file(f)
    return parser


def search_institutions(query: str, fi_cfg_path: Path) -> list[InstitutionProfile]:
    """Case-insensitive search of fi.cfg [NAMES] and section keys."""
    parser = _load_parser(fi_cfg_path)
    q = query.casefold()
    matches: list[InstitutionProfile] = []
    for key in parser.sections():
        if key == "NAMES":
            continue
        profile = institution_profile(key, fi_cfg_path, parser=parser)
        if q in key.casefold() or q in profile.display_name.casefold():
            matches.append(profile)
    matches.sort(key=lambda p: (p.display_name.casefold(), p.key))
    return matches


def institution_profile(
    key: str, fi_cfg_path: Path, parser: configparser.ConfigParser | None = None
) -> InstitutionProfile:
    if parser is None:
        parser = _load_parser(fi_cfg_path)
    if key == "NAMES" or not parser.has_section(key):
        raise KeyError(key)
    # fi.cfg indexes display names by the numeric OFX Home ID, not the section key.
    name_id = parser.get(key, "ofxhome", fallback=key)
    display_name = parser.get("NAMES", name_id, fallback=key)
    return InstitutionProfile(
        key=key,
        display_name=display_name,
        url=_option(parser, key, "url"),
        org=_option(parser, key, "org"),
        fid=_option(parser, key, "fid"),
        bankid=_option(parser, key, "bankid"),
        brokerid=_option(parser, key, "brokerid"),
    )


def _option(parser: configparser.ConfigParser, section: str, name: str) -> str | None:
    if parser.has_option(section, name):
        value = parser.get(section, name).strip()
        return value or None
    return None


def format_ofxclient_template(
    profile: InstitutionProfile,
    *,
    ledger_account: str,
    account_number: str,
    account_type: str = "CHECKING",
    routing_number: str | None = None,
    username: str = "YOUR_USERNAME",
    password: str = "%{secured}",
    section_name: str | None = None,
) -> str:
    """Return an ofxclient.ini section users can merge into their config."""
    section = section_name or profile.key.upper()
    routing = routing_number or profile.bankid or "ROUTING_NUMBER"
    lines: Iterable[str] = [
        f"[{section}]",
        f"account_type = {account_type}",
        f"description = {ledger_account}",
        f"institution.id = {profile.fid or 'FID'}",
        f"institution.org = {profile.org or 'ORG'}",
        f"institution.password = {password}",
        f"institution.url = {profile.url or 'https://example.invalid/ofx'}",
        f"institution.username = {username}",
        f"local_id = {section}",
        f"number = {account_number}",
        f"routing_number = {routing}",
        "",
    ]
    return "\n".join(lines)


def format_profile_text(profile: InstitutionProfile) -> str:
    fields = [
        ("name", profile.display_name),
        ("key", profile.key),
        ("url", profile.url),
        ("org", profile.org),
        ("fid", profile.fid),
        ("bankid", profile.bankid),
        ("brokerid", profile.brokerid),
    ]
    return "\n".join(f"{label}: {value or '(not set)'}" for label, value in fields)


def require_fi_cfg_path(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise FileNotFoundError(path)
        return path
    path = default_fi_cfg_path()
    if path is None:
        raise RuntimeError(
            "ofxtools is not installed; install ledger-autosync with the "
            "ofxtools extra or pass --fi-cfg PATH to a fi.cfg file"
        )
    if not path.is_file():
        raise FileNotFoundError(path)
    return path
