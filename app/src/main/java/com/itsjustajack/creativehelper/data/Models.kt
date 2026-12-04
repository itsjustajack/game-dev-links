package com.itsjustajack.creativehelper.data

/** The five makes on the home screen. */
enum class Kind(val label: String) {
    WORLD("World"), PERSON("Person"), MAGIC("Magic"), STORY("Story"), THING("Thing")
}

enum class Shelf { KEPT, MAYBE }

/** One saved card in My Book. */
data class Entry(
    val id: Long,
    val shelf: Shelf,
    val title: String,
    val text: String,
)

/**
 * A power or a story that is being built step by step.
 * [parts] holds the kept answer for each finished step, in order.
 */
data class Draft(val parts: List<String> = emptyList()) {
    val step: Int get() = parts.size + 1
}

data class Book(
    val canon: String? = null,
    val entries: List<Entry> = emptyList(),
    /** Every name the user has kept, used for the clash check. Never shown as a list. */
    val keptNames: List<String> = emptyList(),
    /** Names of people the user kept, so a Thing can have one owner. */
    val people: List<String> = emptyList(),
    val magicDraft: Draft = Draft(),
    val storyDraft: Draft = Draft(),
)

/** A public repo the user pasted in. Its text lives in the app's private storage. */
data class AddedRepo(
    val slug: String,
    val url: String,
    val textFiles: Int,
    val addedAt: Long,
)

/** One short line learned from a repo, sorted by what it is about. */
data class Snippet(val topic: String, val text: String, val repo: String)
