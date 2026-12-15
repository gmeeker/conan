import os
import platform

import pytest

from conan.test.utils.tools import TestClient


@pytest.mark.skipif(platform.system() != "Windows", reason="Requires Windows")
@pytest.mark.parametrize("toolchain, script", [
    ("AutotoolsToolchain", "conanautotoolstoolchain.bat"),
    ("GnuToolchain", "conangnutoolchain.bat")
])
def test_msvc_arm64ec_nm(toolchain, script):
    """ NM is a script that translates the ARM64EC symbols of dumpbin for libtool """
    client = TestClient(path_with_spaces=False)
    client.save({"conanfile.txt": f"[generators]\n{toolchain}"})
    settings = ('-s os=Windows -s compiler=msvc -s compiler.version=194 -s compiler.runtime=dynamic '
                '-c tools.microsoft.msbuild:installation_path=C:/')
    client.run(f"install . -s arch=armv8 {settings}")
    assert "conan_arm64ec_nm" not in client.load(script)
    assert not os.path.exists(os.path.join(client.current_folder, "conan_arm64ec_nm.sh"))

    client.run(f"install . -s arch=arm64ec {settings}")
    assert "conan_arm64ec_nm.sh -symbols" in client.load(script)
    assert client.load("conan_arm64ec_nm.sh").startswith("#!/bin/sh\ndumpbin")
