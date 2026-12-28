#!/usr/bin/env python3
"""Make a new figure inside a project, and keep the project's figure folder in order.

    python init_figure.py <project> <Name> [--plane | --structure | --diagram | --scene | --compose]
    python init_figure.py --update   <project>                    bring _style/ up to date with this skill
    python init_figure.py --keep-old <project> <figure>           copy a figure to _src/_old/ before redrawing it
    python init_figure.py --rename   <project> <figure> <NewName> rename a figure everywhere
    python init_figure.py --migrate  <project> [--dry-run]        convert a project made before version 1.0.0

Layout (figures/ is the default; --dir Draw uses another folder, found again on its own later):

    figures/
      01_LPSC_DOS.png  01_LPSC_DOS.pdf     every picture, directly here
      Fig1.png         Fig1.pdf            composites (--compose): named after the figure of the paper
      _src/
        01_LPSC_DOS/   plot.py  data/      what the picture is made from; notes = first lines of plot.py
        _style/                            pubstyle.py and helpers, colors.json
        _old/                              earlier versions (only when there are any)

Names: at most three words, System_Type (LPSC_DOS, NCM_voltage); the two-digit number is added here.

  (nothing)     curves, bars, maps ... from data files
  --plane       Multiwfn plane map (ELF, density), atoms on the plane marked automatically
  --structure   crystal or molecule: balls, bonds, coordination polyhedra
  --diagram     boxes and arrows (workflow, network): diagram.typ, needs the package typst
  --scene       schematic of an interface or electrode (particles, electrolyte, carbon, ion paths)
  --compose     several figures and pictures on one page with (a) (b) (c)

Standard library only.
"""
import ast
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SRC, STYLE, OLD, SUBMIT = "_src", "_style", "_old", "_submit"
KINDS = ("--plane", "--structure", "--diagram", "--scene", "--compose")
# kept identical to this skill's copies in every project's _style/
MODULES = ("pubstyle.py", "pubparts.py", "pubplots.py", "pubstruct.py", "pubscene.py",
           "pubcompose.py", "pubdiagram.py", "stormy.typ")
NUMBERED = re.compile(r"(\d{2,3})_(.+)")
PICTURE = r"(_normal|_soft)?(_transparent)?\.(png|pdf|svg|tif)"
MAX_WORDS, MAX_CHARS = 3, 28

try:  # Windows legacy code pages must not crash on non-ASCII paths
    sys.stdout.reconfigure(errors="backslashreplace")
except (AttributeError, ValueError):
    pass


class Stop(Exception):
    """A request that cannot be done; the message says why. Nothing was changed."""


# ------------------------------------------------------------------ finding things

def project_root(arg: str) -> Path:
    root = Path(arg).expanduser().resolve()
    if not root.is_dir():
        raise Stop(f"Project folder not found: {root}\nCheck the path; nothing was created. "
                   "(Create the folder yourself if it is new.)")
    return root


def figure_root(root: Path, dirname: str | None) -> Path:
    """The folder that holds the pictures and _src/. It need not exist yet."""
    if dirname is not None:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", dirname):
            raise Stop("--dir must be one folder name of English letters, digits, _ . + - (e.g. Draw), "
                       "not a path.")
        return root / dirname
    if is_new_layout(root) or is_old_layout(root):
        return root
    found = sorted(p for p in root.iterdir() if p.is_dir() and (is_new_layout(p) or is_old_layout(p)))
    if len(found) > 1:
        raise Stop("More than one figure folder in this project: " + ", ".join(p.name for p in found)
                   + ". Choose one with --dir NAME.")
    return found[0] if found else root / "figures"


def is_new_layout(p: Path) -> bool:
    return (p / SRC / STYLE).is_dir()


def is_old_layout(p: Path) -> bool:
    return (p / STYLE).is_dir() and p.name != SRC and not is_new_layout(p)


def need_new_layout(figures: Path, root: Path) -> None:
    if is_old_layout(figures):
        raise Stop(f"{figures} still has the layout from before version 1.0.0. Convert it first:\n"
                   f"  python init_figure.py --migrate {root} --dry-run     (shows what would move)\n"
                   f"  python init_figure.py --migrate {root}")


def find_figure(figures: Path, name: str) -> Path:
    """_src/01_LPSC_DOS from "01_LPSC_DOS", "LPSC_DOS" or "01"."""
    src = figures / SRC
    dirs = [d for d in src.iterdir() if d.is_dir() and not d.name.startswith("_")] if src.is_dir() else []
    hits = [d for d in dirs if d.name == name]
    if not hits:
        hits = [d for d in dirs if (m := NUMBERED.fullmatch(d.name)) and name in m.groups()]
    if len(hits) != 1:
        raise Stop(f"{'no' if not hits else 'more than one'} figure called {name!r} in {src}; there are: "
                   + (", ".join(sorted(d.name for d in dirs)) or "none"))
    return hits[0]


def pictures_of(name: str, *folders: Path) -> list[Path]:
    pat = re.compile(re.escape(name) + PICTURE)
    return [f for d in folders if d.is_dir() for f in d.iterdir() if f.is_file() and pat.fullmatch(f.name)]


# ------------------------------------------------------------------ names

# names Windows refuses, whatever the extension
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


def check_name(name: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", name):
        raise Stop("Name must be English letters, digits, _ . + - only (no spaces, no Chinese).")
    if re.match(r"\d{2,3}(_|$)", name):
        raise Stop("Give the name without the number; the number is added automatically.")
    if name.endswith("."):
        raise Stop("Name must not end with a dot (Windows cannot create such a folder).")
    if name.split(".")[0].upper() in _RESERVED:
        raise Stop(f"'{name}' is a reserved device name on Windows; choose another name.")
    if len(name.split("_")) > MAX_WORDS or len(name) > MAX_CHARS:
        raise Stop(f"'{name}' is too long: at most {MAX_WORDS} words and {MAX_CHARS} characters, "
                   "System_Type, e.g. LPSC_DOS, NCM_voltage. Details belong in the notes of plot.py.")


def next_number(src: Path) -> int:
    used = [int(m.group(1)) for p in src.iterdir() if p.is_dir() and (m := NUMBERED.fullmatch(p.name))]
    return max(used, default=0) + 1


# ------------------------------------------------------------------ _style/

def version(path: Path, key: str = "STYLE_VERSION") -> tuple[int, ...]:
    m = re.search(rf'^{key} = "?([\d.]+)"?', path.read_text(encoding="utf-8"), re.M) if path.exists() else None
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def dotted(v: tuple[int, ...]) -> str:
    return ".".join(map(str, v)) if any(v) else "no version"


def free(path: Path) -> Path:
    """path, or path_2, path_3 ... when it is taken."""
    out, n = path, 2
    while out.exists():
        out, n = path.with_name(f"{path.name}_{n}"), n + 1
    return out


def sync_style(src: Path) -> None:
    """Create _src/_style/ or bring it to this skill's version; the replaced files go to
    _src/_old/_style_<version>/. colors.json stays, unless the palette itself is new."""
    style, new = src / STYLE, version(SKILL / "scripts" / "pubstyle.py")
    fresh = not (style / "pubstyle.py").exists()
    old = version(style / "pubstyle.py")
    if old > new:
        print(f"WARNING: {style} ({dotted(old)}) is newer than this skill ({dotted(new)}); left unchanged. "
              "Update the installed skill instead.")
        return
    style.mkdir(parents=True, exist_ok=True)
    changed = [m for m in MODULES if not (style / m).exists()
               or (style / m).read_bytes() != (SKILL / "scripts" / m).read_bytes()]
    replaced = [m for m in changed if (style / m).exists()]
    keep = free(src / OLD / f"_style_{dotted(old).replace(' ', '_')}")
    if replaced:
        keep.mkdir(parents=True)
        for m in replaced:
            shutil.move(str(style / m), str(keep / m))
    for m in changed:
        shutil.copy2(SKILL / "scripts" / m, style / m)
    reg = style / "colors.json"
    if not reg.exists():
        reg.write_text("{}\n", encoding="utf-8")
    elif sync_palette(reg):
        keep.mkdir(parents=True, exist_ok=True)
        shutil.move(str(reg), str(keep / "colors.json"))
        reg.write_text("{}\n", encoding="utf-8")
        print("NEW PALETTE: the project starts with an empty colour registry, so elements get their new "
              f"colours on the next redraw (old registry: {keep / 'colors.json'})")
    if fresh:
        print(f"created {style} (style {dotted(new)})")
    elif replaced:
        print(f"UPDATED {style}: {dotted(old)} -> {dotted(new)} (old copies: {keep}). Redraw the figures "
              "by running their plot.py again.")
    else:
        print(f"style up to date ({dotted(new)})")


def sync_palette(reg: Path) -> bool:
    """True when colors.json belongs to an older palette than this skill's."""
    try:
        stored = json.loads(reg.read_text(encoding="utf-8") or "{}")
    except ValueError:
        print(f"WARNING: {reg} is damaged and was left alone; restore it from version control")
        return False
    has_colors = any(isinstance(v, dict) and v for k, v in stored.items() if k != "_palette")
    old = stored.get("_palette", 1 if has_colors else None)
    return old is not None and old < version(SKILL / "scripts" / "pubstyle.py", "PALETTE_VERSION")[0]


# ------------------------------------------------------------------ commands

def new_figure(root: Path, dirname, name: str, kind: str) -> None:
    check_name(name)
    figures = figure_root(root, dirname)
    need_new_layout(figures, root)
    src = figures / SRC
    sync_style(src)
    folder = src / (name if kind == "compose" else f"{next_number(src):02d}_{name}")
    if folder.exists():
        raise Stop(f"{folder} already exists.")
    folder.mkdir()
    if kind != "diagram":                                    # a diagram has no data, only diagram.typ
        (folder / "data").mkdir()
    suffix = f"_{kind}" if kind else ""
    files = [(f"plot{suffix}_template.py", "plot.py")]
    if kind == "diagram":
        files.append(("diagram_template.typ", "diagram.typ"))
    for template, dst in files:
        text = (SKILL / "templates" / template).read_text(encoding="utf-8")
        (folder / dst).write_text(text.replace("__FIGURE_NAME__", folder.name), encoding="utf-8")
    print(f"created {folder}")
    print({"": "next: copy the data into data/, fill in the notes and labels of plot.py, run it",
           "plane": "next: copy plane.txt and atoms.txt into data/, fill in the notes of plot.py, run it",
           "structure": "next: copy the structure (CONTCAR, CIF, xyz) into data/, fill in the notes of plot.py, run it",
           "diagram": "next: draw in diagram.typ (references/diagrams.md), fill in the notes of plot.py, run it",
           "scene": "next: arrange the parts in plot.py (references/scenes.md), fill in the notes, run it",
           "compose": "next: set PANELS and LAYOUT in plot.py (references/compose.md), run it"}[kind])
    print(f"the picture will appear as {figures / (folder.name + '.png')}")


def keep_old(root: Path, dirname, name: str) -> None:
    """Copy plot.py (or diagram.typ, data/) and the pictures of a figure to _src/_old/<figure>_<date>/."""
    figures = figure_root(root, dirname)
    need_new_layout(figures, root)
    folder = find_figure(figures, name)
    keep = free(figures / SRC / OLD / f"{folder.name}_{datetime.date.today()}")
    shutil.copytree(folder, keep, ignore=shutil.ignore_patterns("draft", "__pycache__"))
    for f in pictures_of(folder.name, figures, figures / SUBMIT):
        shutil.copy2(f, keep / f.name)
    print(f"kept: {keep}")


def rename(root: Path, dirname, name: str, new: str) -> None:
    figures = figure_root(root, dirname)
    need_new_layout(figures, root)
    folder = find_figure(figures, name)
    check_name(new)
    m = NUMBERED.fullmatch(folder.name)
    target = f"{m.group(1)}_{new}" if m else new
    move_figure(figures, folder, target)
    print(f"renamed {folder.name} -> {target}")
    old_short = m.group(2) if m else folder.name
    for plot in sorted((figures / SRC).glob("*/plot.py")):     # composites that use it by name
        text = plot.read_text(encoding="utf-8")
        fixed = re.sub(rf'(["\']){re.escape(folder.name)}\1', rf'\g<1>{target}\1', text)
        fixed = re.sub(rf'(["\']){re.escape(old_short)}\1', rf'\g<1>{new}\1', fixed) if "pubcompose" in text else fixed
        if fixed != text:
            plot.write_text(fixed, encoding="utf-8")
            print(f"  updated the name in {plot.parent.name}/plot.py")


def move_figure(figures: Path, folder: Path, target: str) -> None:
    """Rename _src/<folder> to <target> with its pictures and the first line of its notes."""
    dest = figures / SRC / target
    if dest.exists():
        raise Stop(f"{dest} already exists.")
    for f in pictures_of(folder.name, figures, figures / SUBMIT):
        f.rename(f.with_name(target + f.name[len(folder.name):]))
    old = folder.name
    folder.rename(dest)
    for script in (dest / "plot.py", dest / "diagram.typ"):
        if script.exists():
            text = script.read_text(encoding="utf-8")
            script.write_text(text.replace(old, target), encoding="utf-8")


def convert_structure_script(plot: Path, name: str) -> bool:
    """Rewrite a structure figure's plot.py from before 1.0.0 on the current template, keeping its
    settings. False (file untouched) when it holds something the template has no line for."""
    old, found = plot.read_text(encoding="utf-8"), {}
    keys = dict(STRUCTURE_FILE="STRUCTURE", SMILES="SMILES", VIEW="VIEW", SUPERCELL="SUPERCELL",
                BONDS="BONDS", RADII="RADII", PACKAGES="PACKAGES", MODES="MODES")
    for node in ast.parse(old).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            key, value = node.targets[0].id, ast.get_source_segment(old, node.value)
            if key == "MOLFILE" and value != "None":
                return False
            if key in keys:
                found[keys[key]] = value
    new = (SKILL / "templates" / "plot_structure_template.py").read_text(encoding="utf-8")
    for key, value in found.items():
        new = re.sub(rf"^{key} = .*?(\s*#.*)?$", lambda m: f"{key} = {value}{m.group(1) or ''}", new,
                     count=1, flags=re.M)
    new = (new.replace("__FIGURE_NAME__", name).replace("__WHAT_IT_SHOWS__", "见 README.md")
              .replace("__WHERE_THE_STRUCTURE_CAME_FROM__", "见 README.md"))
    plot.write_text(new, encoding="utf-8")
    return True


def migrate(root: Path, dirname, dry: bool) -> None:
    """Convert figures/NNN_name/{plot.py,data,output,archive,README.md} to the flat layout.
    Files are moved, never deleted, except the copies in _preview/."""
    figures = figure_root(root, dirname)
    if not is_old_layout(figures):
        raise Stop(f"{figures} has nothing to migrate (no {STYLE}/ from an older version directly in it).")
    folders = sorted(p for p in figures.iterdir() if p.is_dir() and re.fullmatch(r"\d{3}_.+", p.name))
    plan, notes = [], []                                     # (from, to)
    src = figures / SRC
    plan.append((figures / STYLE, src / STYLE))
    names = {}
    for f in folders:
        n = int(f.name[:3])
        names[f] = new = f"{n:02d}_{f.name[4:]}"
        old = src / OLD / new
        plan.append((f, src / new))
        out = f / "output"
        found = [p for p in out.rglob("*") if p.is_file()] if out.is_dir() else []
        modes = {m for p in found for m in ("normal", "soft") if f"_{m}" in p.name[len(f.name):]}
        text = (f / "plot.py").read_text(encoding="utf-8") if (f / "plot.py").exists() else ""
        # structure figures: the overview, or the one chosen package, is the picture of the figure
        shown = {}
        if "render_all" in text:
            for m in modes:
                sheet = [p for p in found if p.name == f"{f.name}_{m}_compare.png"]
                single = [p for p in found if p.parent == out
                          and re.fullmatch(rf"_{m}_[\w-]+\.png", p.name[len(f.name):])]
                if sheet or len(single) == 1:
                    shown[(sheet or single)[0]] = f"_{m}.png"
        for p in found:
            rest = shown.get(p) or (p.name[len(f.name):] if p.name.startswith(f.name) else None)
            if rest is None or not re.fullmatch(PICTURE, rest):      # packages, checks.txt ...
                plan.append((src / new / p.relative_to(f), old / "output" / p.relative_to(out)))
                continue
            if len(modes) == 1:
                rest = re.sub(r"^_(normal|soft)", "", rest)
            extra = rest.endswith((".svg", ".tif", "_transparent.png"))
            plan.append((src / new / p.relative_to(f), (figures / SUBMIT if extra else figures) / (new + rest)))
        if (f / "archive").is_dir() and any((f / "archive").iterdir()):
            plan.append((src / new / "archive", old / "archive"))
    if dry:
        print(f"would convert {len(folders)} figures in {figures}:")
        for a, b in plan:
            print(f"  {a.relative_to(figures)}  ->  {b.relative_to(figures)}")
        print("  _preview/ (copies) would be removed. Nothing was changed; run again without --dry-run.")
        return
    for a, b in plan:
        b.parent.mkdir(parents=True, exist_ok=True)
        if a.exists():
            shutil.move(str(a), str(b if not b.exists() else free(b)))
    if (src / STYLE / "archive").is_dir():
        shutil.move(str(src / STYLE / "archive"), str(free(src / OLD / "_style_archive")))
    for f, new in names.items():
        d = src / new
        for sub in ("output", "archive"):
            for p in sorted((d / sub).rglob("*"), reverse=True) if (d / sub).is_dir() else ():
                if p.is_dir() and not any(p.iterdir()):
                    p.rmdir()
            if (d / sub).is_dir() and not any((d / sub).iterdir()):
                (d / sub).rmdir()
        plot = d / "plot.py"
        if plot.exists():
            text = plot.read_text(encoding="utf-8").replace(f.name, new)
            if "render_all" in text:
                (src / OLD / new).mkdir(parents=True, exist_ok=True)
                shutil.copy2(plot, free(src / OLD / new / "plot.py"))
                if convert_structure_script(plot, new):
                    notes.append(f"{new}: plot.py was rewritten on the new template with the old settings "
                                 "(the old one is in _src/_old)")
                else:
                    notes.append(f"{new}: its plot.py uses MOLFILE and must be converted by hand "
                                 "(templates/plot_structure_template.py); the picture itself is kept")
                continue
            text, n = re.subn(r'^AXIS = "black_1\.0pt"', "AXIS = None", text, flags=re.M)
            plot.write_text(text, encoding="utf-8")
            if n:
                notes.append(f"{new}: AXIS was the old default (1.0 pt) and is now None = the new default "
                             "(0.75 pt); it shows on the next redraw")
    preview = figures / "_preview"
    if preview.is_dir():
        for p in preview.iterdir():
            if p.is_file() and any(p.name.startswith(f.name) for f in folders):
                p.unlink()
        if any(preview.iterdir()):
            notes.append("_preview/ still holds files that are not copies of figures; look at them and delete it")
        else:
            preview.rmdir()
    sync_style(src)
    print(f"converted {len(folders)} figures: the pictures are in {figures}, their sources in {src}")
    for n in notes:
        print("NOTE " + n)
    long = [n for n in names.values() if len(n[3:].split("_")) > MAX_WORDS or len(n) > MAX_CHARS + 3]
    if long:
        print("Long names, shorten them with --rename: " + ", ".join(long))


# ------------------------------------------------------------------ command line

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    dirname, rest = None, []
    it = iter(argv)
    for a in it:
        if a == "--dir":
            dirname = next(it, None)
            if dirname is None:
                print("--dir needs a folder name, e.g. --dir Draw")
                return 2
        elif a.startswith("--dir="):
            dirname = a.split("=", 1)[1]
        else:
            rest.append(a)
    flags = [a for a in rest if a.startswith("--")]
    args = [a for a in rest if not a.startswith("--")]
    commands = {"--update": 1, "--update-style": 1, "--keep-old": 2, "--rename": 3, "--migrate": 1}
    cmd = [f for f in flags if f in commands]
    kinds = [f for f in flags if f in KINDS]
    unknown = [f for f in flags if f not in commands and f not in KINDS and f != "--dry-run"]
    if unknown or len(cmd) > 1 or (cmd and kinds) or len(args) != (commands[cmd[0]] if cmd else 2):
        print(f"unknown option {unknown[0]}\n" if unknown else "", __doc__, sep="")
        return 2
    if len(kinds) > 1:
        print(" and ".join(kinds) + " cannot be combined; make one figure for each.")
        return 2
    try:
        root = project_root(args[0])
        if not cmd:
            new_figure(root, dirname, args[1].strip(), kinds[0][2:] if kinds else "")
        elif cmd[0] in ("--update", "--update-style"):
            figures = figure_root(root, dirname)
            need_new_layout(figures, root)
            sync_style(figures / SRC)
        elif cmd[0] == "--keep-old":
            keep_old(root, dirname, args[1])
        elif cmd[0] == "--rename":
            rename(root, dirname, args[1], args[2])
        else:
            migrate(root, dirname, "--dry-run" in flags)
    except Stop as e:
        print(e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
