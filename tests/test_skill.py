# SPDX-License-Identifier: GPL-3.0-or-later
"""The Claude skill in skills/rbx2blend/ must stay installable and true to the tool.

These do not test whether the skill is any good (evals/skill/ does that). They catch the cheap ways
it rots: a broken link, a command or flag the command line no longer has, a manifest pointing at
nothing, development files left in the folder that ships.
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "rbx2blend"
DOCS = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]
DESCRIPTION_LIMIT = 1536   # what Claude Code shows of a description in its skill listing
SUBCOMMANDS = ["render", "check", "receive", "join"]


def frontmatter(text):
    assert text.startswith("---\n"), "the opening --- must be the first line"
    block = text.split("---\n", 2)[1]
    return dict(line.split(": ", 1) for line in block.strip().splitlines())


def cli_help(*sub):
    run = subprocess.run([sys.executable, str(ROOT / "rbx2blend"), *sub, "--help"],
                         capture_output=True, text=True, cwd=ROOT)
    assert run.returncode == 0, run.stderr
    return run.stdout


class SkillFiles(unittest.TestCase):
    def test_frontmatter_names_the_skill_and_fits_the_listing(self):
        meta = frontmatter((SKILL / "SKILL.md").read_text())
        self.assertEqual(meta["name"], SKILL.name)
        self.assertTrue(100 < len(meta["description"]) <= DESCRIPTION_LIMIT)

    def test_description_is_a_safe_plain_yaml_value(self):
        # An unquoted YAML value breaks on ": " or " #", and a broken description means the skill never loads.
        d = frontmatter((SKILL / "SKILL.md").read_text())["description"]
        self.assertNotIn(": ", d)
        self.assertNotIn(" #", d)
        self.assertFalse(d.startswith(("'", '"', "[", "{", ">", "|", "*", "&", "!", "%", "@", "`")))

    def test_skill_md_stays_lean(self):
        self.assertLess(len((SKILL / "SKILL.md").read_text().splitlines()), 500)

    def test_the_folder_that_ships_holds_only_the_skill(self):
        names = {p.name for p in SKILL.iterdir()} - {"dev", ".DS_Store"}   # dev/ is gitignored scratch
        self.assertEqual(names, {"SKILL.md", "references"})
        self.assertIn("skills/rbx2blend/dev/", (ROOT / ".gitignore").read_text())

    def test_every_relative_link_resolves(self):
        for doc in DOCS:
            for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", doc.read_text()):
                if target.startswith(("http://", "https://")):
                    continue
                self.assertTrue((doc.parent / target).exists(), f"{doc.name} links to missing {target}")

    def test_every_reference_file_is_linked_from_skill_md(self):
        text = (SKILL / "SKILL.md").read_text()
        for ref in (SKILL / "references").glob("*.md"):
            self.assertIn(f"references/{ref.name}", text, f"{ref.name} is never linked from SKILL.md")

    def test_no_dashes_used_as_punctuation(self):
        files = [*DOCS, ROOT / ".claude-plugin" / "marketplace.json"]   # this file is left out: it names the entities it forbids
        for doc in files:
            text = doc.read_text()
            for dash in (chr(0x2014), chr(0x2013)):
                self.assertNotIn(dash, text, doc.name)
            self.assertNotIn("&mdash;", text, doc.name)
            self.assertNotIn("&ndash;", text, doc.name)
            self.assertIsNone(re.search(r"\w - \w", text), doc.name)


class SkillMatchesTheTool(unittest.TestCase):
    def test_every_subcommand_and_flag_the_skill_names_exists(self):
        helps = cli_help()
        for sub in SUBCOMMANDS:
            helps += cli_help(sub)
        named_flags, named_subs = set(), set()
        for doc in DOCS:
            text = doc.read_text()
            named_flags |= set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", text))
            named_subs |= set(re.findall(r"\./rbx2blend (\w+)", text))
        self.assertTrue(named_subs, "the skill names no commands")
        self.assertEqual(sorted(named_subs - set(SUBCOMMANDS)), [])
        missing = sorted(f for f in named_flags if f not in helps)
        self.assertEqual(missing, [], "the skill names flags the command line does not have")

    def test_the_files_the_skill_points_at_exist(self):
        for rel in ("roblox/dump_scene.luau", "docs/format.md", "examples/example.json"):
            self.assertTrue((ROOT / rel).exists(), rel)
        text = "".join(d.read_text() for d in DOCS)
        self.assertIn("roblox/dump_scene.luau", text)

    def test_the_settings_the_skill_names_are_in_the_luau_script(self):
        luau = (ROOT / "roblox" / "dump_scene.luau").read_text()
        for setting in ("NAME", "SEND", "PORT", "ROOT", "MOTION"):
            self.assertRegex(luau, rf"(?m)^local {setting} =", setting)

    def test_the_skill_states_exactly_how_far_the_script_was_run_in_studio(self):
        # Updated 10 Dec 2026: the script WAS run in Studio once, on a still scene. The guard now
        # checks the skill says that much and names what is still untested, so it cannot overclaim.
        text = " ".join((SKILL / "SKILL.md").read_text().split())
        self.assertIn("has been run in Studio once", text)
        self.assertIn("Motion recording, `print` mode, joints, lights and characters have not been run in Studio", text)

    def test_no_motion_dump_gets_a_still_not_a_one_frame_gif(self):
        text = " ".join((SKILL / "SKILL.md").read_text().split())
        self.assertIn("say there is no motion and render a still PNG instead", text)
        self.assertIn("Never make a one-frame GIF or video", text)

    def test_skill_states_which_shapes_were_checked_against_studio(self):
        # Updated 10 Dec 2026: the wedge direction was checked in Studio and matches; CornerWedge
        # is still a box and the Head is unchecked, and the skill must keep saying so.
        text = " ".join((SKILL / "SKILL.md").read_text().split())
        self.assertIn("Wedge slope direction (high at the back, +Z) was checked against Studio", text)
        self.assertIn("CornerWedge is drawn as a box", text)
        self.assertIn("the Head shape is unchecked", text)


class Manifest(unittest.TestCase):
    def test_marketplace_manifest_points_at_the_skill(self):
        manifest = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        self.assertTrue(manifest["name"] and manifest["owner"]["name"])
        (entry,) = manifest["plugins"]
        self.assertEqual(entry["name"], "rbx2blend")
        self.assertTrue(entry["source"].startswith("./"))
        self.assertTrue((ROOT / entry["source"] / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
