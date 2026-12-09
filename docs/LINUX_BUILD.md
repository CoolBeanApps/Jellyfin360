# Linux native build notes

The historical 0.13.3 baseline XEX was compiled on x86-64 Linux using Microsoft's Xbox 360
PowerPC compiler/linker through a patched Wibo loader. This is a real native
Xbox 360 binary. The build does not use a Windows desktop Jellyfin executable.

## Inputs

- Xbox 360 XDK: `bin/win32` with cl.exe, c1.dll, c1xx.dll, c2.dll, link.exe,
  imagexex.exe and their runtime DLLs; `include/xbox`, `lib/xbox`, and
  `TechPreview/Jul12Compiler/include/xbox`. SDK tools are external build inputs.
- Wibo source at https://github.com/freeqaz/wibo, commit
  `a127420b864d0007860c3dfca16e86b0c5b2e5cb`, with
  `toolchain/wibo-jellyfin360.patch` applied using `patch -p1`.
- An isolated copy of `bin/win32/link.exe` and its supporting DLLs. Build the Wibo
  source's `dll/mspdb/mspdb_dll.cpp` with its `mspdb.def` using 32-bit MinGW,
  and place the resulting open-source shim beside this isolated linker under
  both `mspdbXX.dll` and `mspdb100.dll`. The client build uses `/Z7` and
  `/PDB:NONE`; the shim supplies linker bookkeeping, not Xbox runtime APIs.
- Python 3 with `cryptography` installed for converting the SDK's development
  image to an unencrypted homebrew image.

Wibo was built in Release with LTO and liburing disabled, embedded Wine CRT
support enabled, and CMake fixture auto-building disabled. Its normal CMake,
Ninja, C++ compiler, Python/libclang, and mimalloc dependencies are still needed.
The pinned mimalloc checkout used was `69c5c5c402bf0414ff4a366697ecbd5c7578dc02`.
A source patch is provided; no proprietary SDK files or prebuilt Wibo are bundled.

## Build

Prepare the source with `python3 scripts/prepare_direct.py --output work/native`. From the repository root:

```bash
python3 scripts/build_native.py \
  --source work/native \
  --xdk /absolute/path/to/xdk \
  --wibo /absolute/path/to/patched/wibo \
  --linker /absolute/path/to/isolated/link.exe \
  --output work/native-build --jobs 4
```

The driver compiles 1,847 source units, archives 21 libraries, links the main
application, runs imagexex, and produces `work/native-build/Unofficial-JFin-360.xex`.
It also writes `build.json` with the executable hash and hardware-test status.
The project manifest is pinned; this driver is not a general MSBuild replacement.
Only Release is supported by the Linux driver. Paths containing spaces were
not part of this build's validation.

## Compatibility changes

The Wibo patch fixes shared-heap ownership across linker threads, adds focused
FormatMessageW and volatile registry-value support, and allows this build to
opt into precommitting PAGE_READWRITE reservations with
`WIBO_PRECOMMIT_RW_RESERVATIONS=1`. The compiler otherwise expects Windows SEH
to grow a reserved buffer on access faults. That option is off by default and
is enabled only for build subprocesses. It is not a general SEH implementation.
Custom daylight-saving timezone conversion remains unsupported by the added
fixed-offset helper. Unknown operations still fail rather than pretending to
succeed. Focused heap/message/registry fixtures are included in the patch.

The prepared native tree also fixes C99-style MilkDrop evaluator files to use
the C++ frontend and gives libmicrohttpd's Xbox CRT callbacks the same writable
section attributes as the Xbox runtime initializer table.

`configure_xex.py` handles only this project's raw/basic development images.
It validates the input digest, removes development-image encryption, adds the
execution/title metadata and LAN socket flags, and updates the header digest.
It does not sign the executable for a stock console. Your console must already
be able to run unsigned homebrew.


## Direct 0.14.0 build notes

The full native build was repeated successfully on 2026-11-28. Wibo was built
with GCC 14, CMake/Ninja, the pinned source and patch above, and Python/libclang.
When selecting a Python interpreter explicitly, pass `-DPython3_EXECUTABLE=...`
to CMake. `AUTOVENV=0` can reuse an already installed matching clang Python
binding rather than creating a per-script virtual environment. Set
`-DLIBCLANG_LIBRARY=/absolute/path/libclang.so` when it is outside system paths.
The PDB shim was built using i686-w64-mingw32-g++ 14 and copied under both names
listed above. See VALIDATION.md and VERIFICATION.json for the resulting build.

## Dashboard title artwork

`python3 scripts/dashboard_branding.py` builds the title SPA from the approved PNGs.
`--check` detects stale generated metadata. The native Linux driver links a PowerPC COFF data section containing that resource
and records its SDK-assigned address in the XEX resource table. The Windows project
configuration references the same resource relative to xbmc360/xex.xml. Both paths validate the
final XEX resource contents before a release package can be produced. The title ID
stays 4A463336 so the app identity and updater remain compatible.
