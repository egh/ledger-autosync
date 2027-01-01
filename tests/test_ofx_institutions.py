import os.path

import pytest

from ledgerautosync.ofx_institutions import (
    format_ofxclient_template,
    institution_profile,
    search_institutions,
)


FI_MINI = os.path.join("fixtures", "fi_mini.cfg")


def test_search_institutions_by_display_name():
    results = search_institutions("foo bank", FI_MINI)
    assert len(results) == 1
    assert results[0].key == "foobank"
    assert results[0].url == "https://foo.example.org/ofx"


def test_institution_profile_includes_org_and_fid():
    profile = institution_profile("foobank", FI_MINI)
    assert profile.display_name == "Synthetic Foo Bank"
    assert profile.org == "FOOORG"
    assert profile.fid == "1234"
    assert profile.bankid == "012345678"


def test_ofxclient_template_uses_synthetic_credentials():
    profile = institution_profile("barcu", FI_MINI)
    text = format_ofxclient_template(
        profile,
        ledger_account="Assets:Checking:Bar",
        account_number="0123456798",
        account_type="CHECKING",
    )
    assert "institution.url = https://bar.example.org/ofx" in text
    assert "description = Assets:Checking:Bar" in text
    assert "institution.username = YOUR_USERNAME" in text


def test_unknown_institution_raises():
    with pytest.raises(KeyError):
        institution_profile("missing", FI_MINI)


def test_cli_ofx_search(capsys):
    from ledgerautosync.cli import run

    run(["--ofx-search", "foo", "--fi-cfg", FI_MINI])
    out = capsys.readouterr().out
    assert "foobank" in out
    assert "Synthetic Foo Bank" in out


@pytest.mark.parametrize(
    "args",
    [
        ["--ofx-institution", "missing", "--fi-cfg", FI_MINI],
        ["--ofx-search", "foo", "--fi-cfg", "missing.cfg"],
        ["--ofx-search", "foo", "--ofx-institution", "foobank", "--fi-cfg", FI_MINI],
        ["--ofx-search", "foo", "--ofxclient-template", "--fi-cfg", FI_MINI],
    ],
)
def test_invalid_lookup_arguments(args, capsys):
    from ledgerautosync.cli import run

    with pytest.raises(SystemExit) as error:
        run(args)
    assert error.value.code == 2
    assert "error:" in capsys.readouterr().err
