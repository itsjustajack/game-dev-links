package com.itsjustajack.creativehelper.engine

import com.itsjustajack.creativehelper.data.Snippet

/**
 * Learns short rules from a repo's text, without any AI.
 *
 * It reads one line at a time, cleans off Markdown, keeps only short plain sentences,
 * and sorts each one by what it is about (magic cost, a place, a person...).
 * It never keeps a whole file: only single sentences, which the app shows one at a time
 * next to its own idea.
 */
object Learner {

    val TEXT_EXTENSIONS = setOf("md", "txt", "json", "yaml", "yml")
    val SKIP_DIRS = setOf(".git", "node_modules")
    const val MAX_FILE_BYTES = 1_000_000L

    /** Files that talk about the project, not about stories. */
    private val skipFilePrefixes = listOf("security", "changelog", "code_of_conduct", "contributing", "license")

    private val magicWord = Regex("""\b(magic|magical|spells?|powers?)\b""")

    /** Topic keys, and the words that point to each one. Checked in this order. Magic topics need a magic word too. */
    private val topics: List<Triple<String, List<String>, Boolean>> = listOf(
        Triple("magic4", listOf("goes wrong", "backfire", "failure", "fails", "misuse", "overuse", "consequence"), true),
        Triple("magic3", listOf("cost", "price", "toll", "sacrifice", "pay "), true),
        Triple("magic2", listOf("cannot", "can't", "limit", "constraint", "restrict", "weakness"), true),
        Triple("magic1", listOf(""), true),
        Triple("story1", listOf("opening", "inciting", "first chapter", "first page", "hook", "begin", "starts"), false),
        Triple("story2", listOf("turning point", "midpoint", "reversal", "twist", "turns", "crisis"), false),
        Triple("story3", listOf("ending", "climax", "payoff", "resolution", "finale"), false),
        Triple("thing", listOf("artifact", "artefact", "weapon", "relic", "sword"), false),
        Triple("person", listOf("character", "protagonist", "antagonist", "flaw", "wound", "the lie"), false),
        Triple("world", listOf("place", "location", "city", "culture", "region", "faction", "landscape", "town", "custom"), false),
    )

    /** Words that mean a sentence is about tools, files or the AI itself, not story craft. */
    private val skipWords = listOf(
        "claude", " agent", "skill", "command", "install", "repo ", "repos", ".md", "prompt", "npm", "license",
        "copyright", "contribut", "pull request", "github", " cli", "cli.", "script", "branch", "build", "test",
        "file", "flag", "version", "worktree", "vulnerab", "fetch", "export", "json", "yaml", "option", "default",
        "validat", "template", "field", "frontmatter", "user ", "git ", "symlink", "plugin", "codex", "marketplace",
        "directory", "checkout", "audit",
    )

    private val markdownJunk = Regex("""[*_`>#]+""")
    private val linkPattern = Regex("""\[([^\]]+)]\([^)]*\)""")
    private val listMarker = Regex("""^\s*(?:[-*+]|\d+[.)])\s+""")
    private val sentenceBreak = Regex("""(?<=[.!?])\s+(?=[A-Z])""")

    fun isTextFile(name: String, sizeBytes: Long): Boolean {
        val ext = name.substringAfterLast('.', "").lowercase()
        return ext in TEXT_EXTENSIONS && sizeBytes in 1..MAX_FILE_BYTES
    }

    /** AI-sounding phrases from stop-slop and anti-slop. A line that uses one is never shown. */
    @Volatile var slopPhrases: List<Regex> = emptyList()

    fun setSlop(phrases: List<String>) {
        slopPhrases = phrases.map { Regex("\\b" + Regex.escape(it.lowercase()) + "\\b") }
    }

    fun isStoryFile(name: String): Boolean = skipFilePrefixes.none { name.lowercase().startsWith(it) }

    /** Joins hard-wrapped Markdown lines back into whole paragraphs and list items. */
    fun paragraphs(text: String): List<String> {
        val out = mutableListOf<String>()
        val cur = mutableListOf<String>()
        fun flush() { if (cur.isNotEmpty()) out += cur.joinToString(" "); cur.clear() }
        for (line in text.lines()) {
            val t = line.trim()
            val structural = t.isEmpty() || t.startsWith("#") || t.startsWith("```") || t.startsWith("|") || t.startsWith("<")
            when {
                structural -> flush()
                listMarker.containsMatchIn(t) -> { flush(); cur += t }
                else -> cur += t
            }
        }
        flush()
        return out
    }

    /** Cleans one sentence, or returns null if it is not worth keeping. */
    fun clean(raw: String): String? {
        if (raw.contains("http") || raw.contains("{") || raw.contains("$")) return null
        var s = linkPattern.replace(raw) { it.groupValues[1] }
        s = listMarker.replace(s, "")
        s = markdownJunk.replace(s, "").replace(Regex("\\s+"), " ").trim()
        if (s.length !in 30..170) return null
        if (s.split(' ').size < 6) return null
        if (!s.first().isUpperCase() || s.last() !in ".!?") return null
        if (s.count { it.isLetter() } < s.length * 0.7) return null
        if (s.any { it in "/\\=()[]" }) return null
        val lower = s.lowercase()
        if (skipWords.any { lower.contains(it) }) return null
        if (slopPhrases.any { it.containsMatchIn(lower) }) return null
        return s
    }

    fun topicOf(sentence: String): String? {
        val lower = sentence.lowercase()
        return topics.firstOrNull { (_, words, needsMagic) ->
            (!needsMagic || magicWord.containsMatchIn(lower)) && words.any { lower.contains(it) }
        }?.first
    }

    /** Reads one file's text, one sentence at a time, and keeps what it can learn from. */
    fun learn(text: String, repo: String, into: MutableList<Snippet>, seen: MutableSet<String>) {
        for (para in paragraphs(text)) {
            for (sentence in listMarker.replace(para, "").split(sentenceBreak)) {
                val s = clean(sentence) ?: continue
                val topic = topicOf(s) ?: continue
                if (seen.add(s.lowercase())) into += Snippet(topic, s, repo)
            }
        }
    }

    /** Which learned topics fit a make, best first. */
    fun topicsFor(kindKey: String, step: Int): List<String> = when (kindKey) {
        "MAGIC" -> listOf("magic$step", "magic1")
        "STORY" -> listOf("story$step")
        "WORLD" -> listOf("world")
        "PERSON" -> listOf("person")
        "THING" -> listOf("thing", "magic3")
        else -> emptyList()
    }
}
