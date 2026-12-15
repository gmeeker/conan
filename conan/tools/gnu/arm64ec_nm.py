import os

from conan.tools.files import save
from conan.tools.microsoft import unix_path

# libtool gets the symbols to export from a DLL from "dumpbin -symbols", but it doesn't know
# how ARM64EC objects name the functions:
#  - "#name" in C, and a decorated name with "$$h" in C++. The exported name has none of them
#  - there are extra "$ientry_thunk", "$iexit_thunk"... symbols, that cannot be exported
_ARM64EC_NM = r"""#!/bin/sh
dumpbin "$@" | sed -e '/External *| .*\$i*e[nx][a-z]*_thunk/d' \
    -e 's/\(External *| \)#/\1/' \
    -e '/External *| /s/@\$\$h/@/'
"""


def _arm64ec_nm_path(conanfile):
    return os.path.join(conanfile.generators_folder, "conan_arm64ec_nm.sh")


def is_msvc_arm64ec(conanfile):
    return (conanfile.settings.get_safe("compiler") == "msvc"
            and conanfile.settings.get_safe("arch") == "arm64ec")


def arm64ec_nm(conanfile):
    """ the value of NM for libtool, the script is created by generate_arm64ec_nm() """
    return f"{unix_path(conanfile, _arm64ec_nm_path(conanfile))} -symbols"


def generate_arm64ec_nm(conanfile):
    if is_msvc_arm64ec(conanfile):
        save(conanfile, _arm64ec_nm_path(conanfile), _ARM64EC_NM)
