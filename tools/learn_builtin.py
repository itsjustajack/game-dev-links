#!/usr/bin/env python3
"""Builds app/src/main/assets/knowledge.json from local clones of the knowledge repos.

Run during development only (the app never goes online for this).
Clone each repo into one folder first, named owner_repo for the five extra ones:
    python3 tools/learn_builtin.py <folder with the clones>

Built-in craft tips come ONLY from the three storytelling repos, in this order:
story-skills, claude-creative-writing, great-author-lens (Brandon Sanderson lens).
The slop filter comes from stop-slop and anti-slop. Lines are single sentences, never whole files.
Same rules as Learner.kt, so built-in tips and added repos behave alike.
"""
import json, os, re, sys

ROOT = sys.argv[1]
STORY = [("story-skills", "story-skills"), ("claude-creative-writing", "claude-creative-writing"), ("great-author-lens", "great-author-lens")]
CAP = 40
CRAFT_SKILLS = ("worldbuilding", "theme-craft", "plot-structure", "genre-craft", "character-management", "premise-workshop", "scene-craft")

skip = ["claude", " agent", "skill", "command", "install", "repo ", "repos", ".md", "prompt", "npm", "license", "copyright",
        "contribut", "pull request", "github", " cli", "cli.", "script", "branch", "build", "test", "file", "flag", "version",
        "worktree", "vulnerab", "fetch", "export", "json", "yaml", "option", "default", "validat", "template", "field",
        "frontmatter", "user ", "git ", "symlink", "plugin", "codex", "marketplace", "directory", "checkout", "audit",
        "chapter", "paragraph", "entry", "index", "run ", "table", "record", "story state", "reindex", "warning", "check "]
skipfiles = ("security", "changelog", "code_of_conduct", "contributing", "license")
MW = re.compile(r"\b(magic|magical|spells?|powers?)\b")
topics = [("magic4", ["goes wrong", "backfire", "failure", "fails", "misuse", "overuse", "consequence"], 1),
          ("magic3", ["cost", "price", "toll", "sacrifice", "pay "], 1),
          ("magic2", ["cannot", "can't", "limit", "constraint", "restrict", "weakness"], 1),
          ("magic1", [""], 1),
          ("story1", ["opening", "inciting", "first chapter", "first page", "hook", "begin", "starts"], 0),
          ("story2", ["turning point", "midpoint", "reversal", "twist", "turns", "crisis"], 0),
          ("story3", ["ending", "climax", "payoff", "resolution", "finale"], 0),
          ("thing", ["artifact", "artefact", "weapon", "relic", "sword"], 0),
          ("person", ["character", "protagonist", "antagonist", "flaw", "wound", "the lie"], 0),
          ("world", ["place", "location", "city", "culture", "region", "faction", "landscape", "town", "custom"], 0)]
LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def slop_phrases():
    out = set()
    p = os.path.join(ROOT, "hardikpandya_stop-slop", "references", "phrases.md")
    for line in open(p, encoding="utf-8", errors="ignore"):
        for q in re.findall(r'"([^"]+)"', line):
            q = re.sub(r"\[X\]", "", q).strip(" :.,").lower()
            if len(q) >= 4:
                out.add(q)
    p = os.path.join(ROOT, "miqdadbadjuber_anti-slop", "skills", "antislop-copywriting", "SKILL.md")
    text = open(p, encoding="utf-8", errors="ignore").read()
    m = re.search(r"Empty AI Vocabulary.*?\*([^*]+)\*", text, re.S)
    if m:
        for w in m.group(1).split(","):
            w = re.sub(r"\(.*?\)", "", w).strip(" .").lower()
            if w:
                out.add(w)
    return sorted(out)


def paragraphs(text):
    cur = []
    for line in text.splitlines():
        t = line.strip()
        if not t or t.startswith(("#", "```", "|", "<")):
            if cur: yield " ".join(cur)
            cur = []
        elif LIST.match(t):
            if cur: yield " ".join(cur)
            cur = [t]
        else:
            cur.append(t)
    if cur: yield " ".join(cur)


def clean(s, slop):
    if "http" in s or "{" in s or "$" in s: return None
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = LIST.sub("", s)
    s = re.sub(r"[*_`>#]+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not (30 <= len(s) <= 170) or len(s.split()) < 6 or not s[0].isupper() or s[-1] not in ".!?": return None
    if sum(c.isalpha() for c in s) < len(s) * .7 or any(c in s for c in "/\\=()[]"): return None
    l = s.lower()
    if any(k in l for k in skip): return None
    if any(re.search(r"\b" + re.escape(p) + r"\b", l) for p in slop): return None
    return s


def topic_of(s):
    l = s.lower()
    for t, words, need in topics:
        if need and not MW.search(l): continue
        if any(w in l for w in words): return t
    return None


def main():
    slop = slop_phrases()
    tips = {}
    seen = set()
    for folder, label in STORY:
        base = os.path.join(ROOT, folder)
        for root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules"))
            # Sanderson lens only from great-author-lens, per Bailey's rule.
            if folder == "great-author-lens" and "brandon-sanderson" not in root: continue
            # Only the craft guides, not example projects, tooling or docs about the repo itself.
            rel = os.path.relpath(root, base)
            if folder == "story-skills" and not any(rel.startswith("skills/" + k) for k in CRAFT_SKILLS): continue
            if folder == "claude-creative-writing" and not rel.startswith("skills"): continue
            for f in sorted(files):
                if f.rsplit(".", 1)[-1].lower() not in ("md", "txt", "json", "yaml", "yml") or f.lower().startswith(skipfiles): continue
                text = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
                if folder == "great-author-lens":
                    # The lens states each model on a "One line:" row; these are magic and climax rules.
                    for one in re.findall(r"\*\*One line\*\*:\s*(.+)", text):
                        s = one.strip()
                        l = s.lower()
                        t = ("magic2" if "cannot" in l or "limit" in l else "story3" if "ending" in l or "pay" in l
                             else "magic1" if "rule" in l else "story2" if "progress" in l else None)
                        if t and s.lower() not in seen:
                            seen.add(s.lower()); tips.setdefault(t, []).append({"s": s, "r": label})
                for para in paragraphs(text):
                    for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z])", LIST.sub("", para)):
                        s = clean(sent, slop)
                        if not s: continue
                        t = topic_of(s)
                        if t and s.lower() not in seen:
                            seen.add(s.lower()); tips.setdefault(t, []).append({"s": s, "r": label})
    # Keep a few per repo per topic so every storytelling repo is heard, first repo first.
    capped = {}
    for t, items in tips.items():
        out = []
        for _, label in STORY:
            out += [i for i in items if i["r"] == label][:CAP // len(STORY) + 4]
        capped[t] = out[:CAP]
    json.dump({"slop": slop, "tips": capped}, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
    print({t: len(v) for t, v in capped.items()}, len(slop), "slop phrases")


main()
