import platform
import textwrap

import pytest

from conan.test.utils.tools import TestClient

# The ARM64EC arguments of cl, lib and link are explicit here and in the recipes, so this only
# tests NM, and not how the toolchains define the others
_profile = textwrap.dedent("""
    include(default)
    [settings]
    arch=arm64ec
    compiler.version=194
    [conf]
    tools.build:cflags=["-arm64EC"]
    tools.build:cxxflags=["-arm64EC"]
    tools.gnu:host_triplet=aarch64-unknown-windows
    tools.microsoft.bash:subsystem=msys2
    tools.microsoft.bash:path=bash.exe
    [buildenv]
    _LINK_=-machine:ARM64EC
    RANLIB=:
    """)

_only_arm64ec = textwrap.dedent("""\
    #ifndef _M_ARM64EC
    #error "Not compiling for ARM64EC"
    #endif
    """)

# A recipe that defines NM has to start from the value of the toolchain
_recipe_autotools_toolchain = """
        tc = AutotoolsToolchain(self)
        env = tc.environment()
        env.define("CXX", "./compile cl -nologo")
        env.define("AR", "./ar-lib lib -machine:ARM64EC")
        env.define("NM", env.vars(self).get("NM", "dumpbin -symbols"))
        tc.generate(env)
"""

_recipe_gnu_toolchain = """
        tc = GnuToolchain(self)
        tc.extra_env.define("CXX", "./compile cl -nologo")
        tc.extra_env.define("AR", "./ar-lib lib -machine:ARM64EC")
        tc.generate()
"""


@pytest.mark.tool("visual_studio", "17")
@pytest.mark.tool("msys2")
@pytest.mark.skipif(platform.system() != "Windows", reason="Requires Windows")
@pytest.mark.parametrize("generate", [_recipe_autotools_toolchain, _recipe_gnu_toolchain],
                         ids=["AutotoolsToolchain", "GnuToolchain"])
@pytest.mark.parametrize("ext, prog_cxx, symbol", [
    ("c", "", "hello"),
    ("cpp", "AC_PROG_CXX", "?hello@@YAHXZ"),
], ids=["C", "C++"])
def test_libtool_shared(generate, ext, prog_cxx, symbol):
    """ libtool exports from the DLL all the symbols that it finds with NM, and without the
    script of the toolchain it fails to read the ARM64EC ones.
    It requires the ARM64/ARM64EC build tools of Visual Studio
    """
    client = TestClient(path_with_spaces=False)
    conanfile = textwrap.dedent("""
        from conan import ConanFile
        from conan.tools.gnu import Autotools, AutotoolsToolchain, GnuToolchain
        class Pkg(ConanFile):
            settings = "os", "compiler", "build_type", "arch"
            win_bash = True

            def generate(self):
                @GENERATE@

            def build(self):
                autotools = Autotools(self)
                autotools.autoreconf()
                autotools.configure(args=["--disable-static"])
                autotools.make()
                self.run("dumpbin -nologo -headers -exports .libs/hello-0.dll")
                self.run("dumpbin -nologo -headers -imports .libs/main.exe")
        """).replace("        @GENERATE@\n", generate)
    configure_ac = textwrap.dedent(f"""\
        AC_INIT([hello], [1.0], [some@email.com])
        AM_INIT_AUTOMAKE([-Wall foreign])
        AC_PROG_CC
        {prog_cxx}
        AM_PROG_AR
        LT_INIT([win32-dll])
        AC_CONFIG_FILES([Makefile])
        AC_OUTPUT
        """)
    makefile_am = textwrap.dedent(f"""\
        lib_LTLIBRARIES = libhello.la
        libhello_la_SOURCES = hello.{ext}
        libhello_la_LDFLAGS = -no-undefined
        bin_PROGRAMS = main
        main_SOURCES = main.{ext}
        main_LDADD = libhello.la
        """)
    main = "int hello(void);\nint main(void) { return hello(); }\n"
    client.save({"conanfile.py": conanfile,
                 "configure.ac": configure_ac,
                 "Makefile.am": makefile_am,
                 f"hello.{ext}": _only_arm64ec + "int hello(void) { return 0; }\n",
                 f"main.{ext}": _only_arm64ec + main,
                 "profile": _profile})
    client.run("build . -pr=profile")
    _, dll, exe = str(client.out).split("Dump of file ")
    # An ARM64EC image declares the x64 machine type, to be loaded by the x64 processes
    for image in (dll, exe):
        assert "machine (x64)" in image
        assert "machine (ARM64)" not in image
    # Exported without the "#" or the "$$h" of the object, and without the thunks
    exported = [line.split()[3] for line in dll.splitlines()
                if len(line.split()) > 3 and line.split()[0].isdigit() and "hello" in line]
    assert exported == [symbol]
    assert "hello-0.dll" in exe
