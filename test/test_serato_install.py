import platform
from pathlib import Path
from unittest import mock

import pytest

from serato_tools.utils.serato_install import SERATO_APP_NAMES, SeratoInstall, get_installed_seratos

from test.helpers.serato_apps import make_app


@pytest.mark.skipif(platform.system() not in {"Windows", "Darwin"}, reason="finds installs only where Serato runs")
def test_installed_seratos_reads_this_oss_installs():
    for install in get_installed_seratos():
        assert install.name in SERATO_APP_NAMES
        assert install.major is not None, install.version


def test_installed_seratos_on_macos_lists_each_app_newest_last(on_macos: Path):
    pro_4 = make_app(on_macos, "Serato DJ Pro.app", "Serato DJ Pro", "4.0.10")
    # a copy kept under another name, which the executable's name still says is Pro
    pro_4_0_9 = make_app(on_macos, "Serato DJ Pro old.app", "Serato DJ Pro", "4.0.9")
    lite = make_app(on_macos, "Serato DJ Lite.app", "Serato DJ Lite", "3.3.5")
    make_app(on_macos, "Serato DJ Tools.app", "Serato DJ Tools", "1.0")
    (on_macos / "Serato DJ Broken.app").mkdir()
    assert get_installed_seratos() == [
        SeratoInstall("Serato DJ Lite", "3.3.5", lite),
        SeratoInstall("Serato DJ Pro", "4.0.9", pro_4_0_9),
        SeratoInstall("Serato DJ Pro", "4.0.10", pro_4),
    ]


def test_installed_seratos_on_windows_lists_each_once(on_windows: mock.Mock):
    pro, lite = SeratoInstall("Serato DJ Pro", "4.0.10.213"), SeratoInstall("Serato DJ Lite", "3.3.5.12")
    # Serato's installer lists Pro twice: its own entry, and its bundled installer's
    on_windows.return_value = [pro, lite, pro]
    assert get_installed_seratos() == [lite, pro]
