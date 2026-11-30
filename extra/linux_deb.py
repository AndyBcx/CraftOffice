#!/usr/bin/env python3
"""CraftOffice .deb packages from the merged Linux build (craftoffice-linux-x86_64).

    python3 extra/linux_deb.py <merged-dir> <launcher-icon.png> <VERSION-file> <out-dir>

Everything goes to /opt/craftoffice in the same layout as the portable package, so the launcher
finds the apps beside itself. Packages:
  craftoffice            the launcher and the dictionaries (szotarak)
  craftoffice-<app>      one per app (Writer, Sheets, …), each with a menu entry and file types;
                         craftoffice-video also carries FFmpeg (tools)
  craftoffice-suite      depends on all of them: `sudo apt install ./craftoffice*.deb`
Library dependencies come from dpkg-shlibdeps; the ones winit/wgpu open at run time are listed by hand.
"""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

SRC, ICON, VERFILE, OUT = sys.argv[1:5]
VER = open(VERFILE).read().strip()
OPT = "opt/craftoffice"
MAINT = "CraftOffice <https://github.com/AndyBcx/CraftOffice>"
RUNTIME = ("libxkbcommon0, libxkbcommon-x11-0, libwayland-client0, libwayland-cursor0, libwayland-egl1, "
           "libx11-6, libxcursor1, libxrandr2, libxi6, libgl1, libegl1, libfontconfig1")
RECOMMENDS = "libvulkan1, mesa-vulkan-drivers, xdg-desktop-portal, zenity | kdialog"

# id -> (short label for the icon, categories, own file extensions)
APPS = {
    "wordcraft": ("Wr", "Office;WordProcessor;", ["docx", "docm", "dotx", "doc", "odt", "rtf", "md", "markdown", "tex", "txt", "htm", "html"]),
    "gridcraft": ("Sh", "Office;Spreadsheet;", ["xlsx", "xlsm", "xltx", "xls", "xlsb", "ods", "csv", "tsv"]),
    "deckcraft": ("Sl", "Office;Presentation;", ["pptx", "pptm", "potx", "ppsx"]),
    "designcraft": ("La", "Office;Publishing;", ["designcraft", "idml", "indd"]),
    "pdfcraft": ("PDF", "Office;Viewer;", ["pdf"]),
    "photocraft": ("Ph", "Graphics;RasterGraphics;", ["psd", "photocraft"]),
    "vectorcraft": ("Ve", "Graphics;VectorGraphics;", ["svg", "ai", "vectorcraft"]),
    "lightcraft": ("Dr", "Graphics;Photography;", ["lightcraft"]),
    "filmcraft": ("Vi", "AudioVideo;Video;AudioVideoEditing;", ["filmcraft"]),
    "effectcraft": ("Mo", "AudioVideo;Video;AudioVideoEditing;", ["effectcraft"]),
    "soundcraft": ("Au", "AudioVideo;Audio;AudioVideoEditing;", ["soundcraft"]),
    "anicraft": ("An", "Graphics;2DGraphics;", ["anicraft", "fla", "xfl"]),
    "figcraft": ("Pr", "Graphics;Development;", ["figcraft", "fig"]),
    "cadcraft": ("CAD", "Graphics;Engineering;", ["cadcraft", "dxf"]),
    "materialcraft": ("Ma", "Graphics;3DGraphics;", ["mcmat", "mcraft", "sbs"]),
    "texturecraft": ("Te", "Graphics;3DGraphics;", ["texturecraft"]),
    "craft-anything": ("Wo", "Graphics;3DGraphics;", []),
    "sketch": ("Sk", "Graphics;RasterGraphics;", ["cosketch"]),
    "photocalendar": ("Ca", "Graphics;Office;", []),
}

def mime_globs():
    m = {}
    try:
        for line in open("/usr/share/mime/globs2", encoding="utf-8"):
            if line.startswith("#"):
                continue
            p = line.strip().split(":")
            if len(p) >= 3 and p[2].startswith("*.") and "*" not in p[2][2:] and "[" not in p[2]:
                m.setdefault(p[2][2:].lower(), p[1])
    except OSError:
        pass
    return m


GLOBS = mime_globs()


def mime_for(ext):
    return GLOBS.get(ext) or f"application/x-craftoffice-{ext}"


def icon(app_id, path, size=256):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import craftoffice_icons
    os.makedirs(os.path.dirname(path), exist_ok=True)
    craftoffice_icons.render(app_id, size).save(path)


def shlibdeps(root):
    bins = []
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.isfile(p) and not os.path.islink(p):
                with open(p, "rb") as fh:
                    if fh.read(4) == b"\x7fELF":
                        bins.append(p)
    if not bins:
        return ""
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/debian")
        open(f"{t}/debian/control", "w").write("Source: x\n\nPackage: x\nArchitecture: amd64\n")
        r = subprocess.run(["dpkg-shlibdeps", "-O", "--ignore-missing-info", "-e", *[os.path.abspath(b) for b in bins]],
                           cwd=t, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr, file=sys.stderr)
        return ""
    m = re.search(r"shlibs:Depends=(.*)", r.stdout)
    deps = m.group(1).strip() if m else ""
    # no upper limits: a binary built elsewhere (FFmpeg) can carry a libc symbol that dpkg maps to
    # "libc6 (<< …)", which would refuse every newer system
    deps = ", ".join(d.strip() for d in deps.split(",") if d.strip() and not re.search(r"\(\s*<", d))
    # Ubuntu 24.04+ / Debian 13 renamed these (t64); either name satisfies
    deps = re.sub(r"\blibasound2( \([^)]*\))?", r"libasound2\1 | libasound2t64", deps)
    return deps


def build(pkg, version, summary, desc, root, depends="", recommends="", arch="amd64"):
    os.makedirs(f"{root}/DEBIAN", exist_ok=True)
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(root) for f in fs
               if not os.path.islink(os.path.join(dp, f))) // 1024
    lines = [f"Package: {pkg}", f"Version: {version}", f"Architecture: {arch}", f"Maintainer: {MAINT}",
             f"Installed-Size: {size}", "Section: editors", "Priority: optional",
             "Homepage: https://github.com/AndyBcx/CraftOffice"]
    if depends:
        lines.append(f"Depends: {depends}")
    if recommends:
        lines.append(f"Recommends: {recommends}")
    lines.append(f"Description: {summary}")
    lines += [" " + (l if l else ".") for l in desc.split("\n")]
    open(f"{root}/DEBIAN/control", "w").write("\n".join(lines) + "\n")
    out = f"{OUT}/{pkg}_{version}_{arch}.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "-z6", "--build", root, out], check=True,
                   stdout=subprocess.DEVNULL)
    print(out, os.path.getsize(out) // 1048576, "MB")
    return pkg


def desktop(path, name, comment, exe, icon_name, categories, mimes, keywords="", wm_class=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    s = ["[Desktop Entry]", "Type=Application", f"Name={name}", f"Comment={comment}",
         f"Exec={exe} %F", f"Icon={icon_name}", "Terminal=false", f"Categories={categories}"]
    if mimes:
        s.append("MimeType=" + "".join(m + ";" for m in mimes))
    if keywords:
        s.append(f"Keywords={keywords}")
    if wm_class:
        # the windows carry the original app id: the dock and the menu show this entry for them
        s.append(f"StartupWMClass={wm_class}")
    open(path, "w").write("\n".join(s) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp()
    jobs = []
    new_mimes = {}

    # the launcher
    r = f"{work}/craftoffice"
    os.makedirs(f"{r}/{OPT}")
    shutil.copy2(f"{SRC}/craftoffice", f"{r}/{OPT}/craftoffice")
    os.chmod(f"{r}/{OPT}/craftoffice", 0o755)
    if os.path.isdir(f"{SRC}/szotarak"):
        shutil.copytree(f"{SRC}/szotarak", f"{r}/{OPT}/szotarak")
    os.makedirs(f"{r}/usr/bin")
    os.symlink(f"/{OPT}/craftoffice", f"{r}/usr/bin/craftoffice")
    os.makedirs(f"{r}/usr/share/icons/hicolor/256x256/apps")
    shutil.copy2(ICON, f"{r}/usr/share/icons/hicolor/256x256/apps/craftoffice.png")
    desktop(f"{r}/usr/share/applications/craftoffice.desktop", "CraftOffice", "Irodai csomag – indító",
            "/usr/bin/craftoffice", "craftoffice", "Office;", [], "office;iroda;birou;")
    core = (r, "CraftOffice", "office suite launcher",
            "A CraftOffice indítója és a magyar/román szótárak.\nAz alkalmazások külön csomagokban: craftoffice-writer, craftoffice-sheets, …\nMindet egyszerre a craftoffice-suite telepíti.",
            "", RUNTIME)

    pkgs = []
    for N in sorted(os.listdir(f"{SRC}/apps")):
        d = f"{SRC}/apps/{N}"
        try:
            meta = json.load(open(f"{d}/craftoffice.json"))
        except OSError:
            continue
        aid, aver = meta["id"], meta.get("version") or "0"
        label, cats, exts = APPS.get(aid, (N.split()[-1][:2], "Office;", []))
        short = N.replace("CraftOffice ", "").lower().replace(" ", "-")
        pkg = f"craftoffice-{short}"
        r = f"{work}/{pkg}"
        os.makedirs(f"{r}/{OPT}/apps")
        shutil.copytree(d, f"{r}/{OPT}/apps/{N}", symlinks=True)
        # CraftOffice's own build: the launcher prefers it and never "updates" it from ArtCraft
        meta["build"] = "craftoffice"
        with open(f"{r}/{OPT}/apps/{N}/craftoffice.json", "w") as mf:
            json.dump(meta, mf)
        os.chmod(f"{r}/{OPT}/apps/{N}/{N}", 0o755)
        if aid == "filmcraft" and os.path.isdir(f"{SRC}/tools"):
            shutil.copytree(f"{SRC}/tools", f"{r}/{OPT}/tools")
            for f in os.listdir(f"{r}/{OPT}/tools"):
                if f == "ffmpeg":
                    os.chmod(f"{r}/{OPT}/tools/{f}", 0o755)
        os.makedirs(f"{r}/usr/bin")
        with open(f"{r}/usr/bin/{pkg}", "w") as w:
            w.write(f'#!/bin/sh\nexec "/{OPT}/apps/{N}/{N}" "$@"\n')
        os.chmod(f"{r}/usr/bin/{pkg}", 0o755)
        icon(aid, f"{r}/usr/share/icons/hicolor/256x256/apps/{pkg}.png")
        mimes = []
        for e in exts:
            m = mime_for(e)
            if m.startswith("application/x-craftoffice-"):
                new_mimes[m] = (e, N)
            if m not in mimes:
                mimes.append(m)
        desktop(f"{r}/usr/share/applications/{pkg}.desktop", N, "A CraftOffice irodai csomag része", f"/usr/bin/{pkg}",
                pkg, cats, mimes, wm_class=("" if aid in ("sketch", "photocalendar") else f"ai.storyteller.{aid}"))
        deps = ", ".join(x for x in ["craftoffice (>= " + VER + ")", shlibdeps(f"{r}/{OPT}")] if x)
        pkgs.append(pkg)
        jobs.append((r, pkg, f"{aver}+co{VER}", f"{N}", f"{N} ({aid} {aver}), a CraftOffice része.", deps, RECOMMENDS))

    # own file types (.designcraft, .cosketch, …) for the system's MIME database
    if new_mimes:
        r0 = core[0]
        os.makedirs(f"{r0}/usr/share/mime/packages")
        x = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">']
        for m, (e, N) in sorted(new_mimes.items()):
            x += [f'  <mime-type type="{m}">', f'    <comment>{N} (.{e})</comment>', f'    <glob pattern="*.{e}"/>', '  </mime-type>']
        x.append("</mime-info>")
        open(f"{r0}/usr/share/mime/packages/craftoffice.xml", "w").write("\n".join(x) + "\n")

    cr, cname, csum, cdesc, _, crt = core
    cdeps = ", ".join(x for x in [crt, shlibdeps(f"{cr}/{OPT}")] if x)
    jobs.append((cr, "craftoffice", VER, "CraftOffice – " + csum, cdesc, cdeps, RECOMMENDS))

    with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        list(ex.map(lambda j: build(j[1], j[2], j[3], j[4], j[0], j[5], j[6]), jobs))

    r = f"{work}/craftoffice-suite"
    os.makedirs(r)
    build("craftoffice-suite", VER, "CraftOffice – the whole suite",
          "Az indító és az összes CraftOffice alkalmazás.\nTelepítés: sudo apt install ./craftoffice*.deb",
          r, ", ".join(["craftoffice (>= " + VER + ")"] + pkgs), "", arch="all")
    shutil.rmtree(work)


main()
