package com.itsjustajack.creativehelper.engine

import com.itsjustajack.creativehelper.data.Kind
import com.itsjustajack.creativehelper.data.Snippet
import kotlin.random.Random

/**
 * Builds ONE idea at a time from small built-in parts. No AI: it picks and joins parts.
 *
 * The parts follow the craft rules of the three storytelling repos:
 * story-skills (place, character, artifact and system templates), claude-creative-writing
 * (cause, consequence, tension) and the Brandon Sanderson craft lens in great-author-lens
 * (limits beat powers, clear costs, a way to fail, promise and payoff).
 * Rules learned from repos the user adds are shown next to the idea and win over the built-in tip.
 */
class IdeaEngine(private val random: Random = Random.Default) {

    /**
     * Craft tips learned from the three storytelling repos while the app was made
     * (see tools/learn_builtin.py). Used until the user adds a repo of their own.
     */
    var builtInTips: List<Snippet> = emptyList()

    data class Idea(val text: String, val rule: String, val ruleFrom: String?)

    fun question(kind: Kind, step: Int): String = when (kind) {
        Kind.WORLD -> "What is this place like?"
        Kind.PERSON -> "Who is this person, in a few words?"
        Kind.THING -> "What kind of thing is it? A weapon, a relic, or something else?"
        Kind.MAGIC -> when (step) {
            1 -> "What should this magic do?"
            2 -> "What should it never be able to do?"
            3 -> "What should it cost to use?"
            else -> "What could go wrong when it is used?"
        }
        Kind.STORY -> when (step) {
            1 -> "How does your story start?"
            2 -> "What turns it around?"
            else -> "How does it end?"
        }
    }

    fun stepTitle(kind: Kind, step: Int): String? = when (kind) {
        Kind.MAGIC -> "Step $step of 4: " + listOf("What it can do", "What it cannot do", "What it costs", "What happens if it goes wrong")[step - 1]
        Kind.STORY -> "Beat $step of 3: " + listOf("How it starts", "What turns it around", "How it ends")[step - 1]
        else -> null
    }

    /**
     * One idea. [name] is the kept name for a person or place. [owner] is a kept person for a Thing.
     * [avoid] holds ideas already shown this time, so Next one always gives something new.
     */
    fun idea(
        kind: Kind, step: Int, answer: String, canon: String, name: String?, owner: String?,
        hero: String?, learned: List<Snippet>, avoid: Set<String>,
    ): Idea {
        val future = isFuture(canon + " " + answer)
        var text = ""
        repeat(40) {
            text = when (kind) {
                Kind.WORLD -> world(name ?: "This place", future)
                Kind.PERSON -> person(name ?: "This person")
                Kind.THING -> thing(answer, owner, future)
                Kind.MAGIC -> pick(magic[step - 1])
                Kind.STORY -> story(step, hero)
            }
            if (text !in avoid) return withRule(kind, step, text, learned, avoid.size)
        }
        return withRule(kind, step, text, learned, avoid.size)
    }

    private fun withRule(kind: Kind, step: Int, text: String, learned: List<Snippet>, turn: Int): Idea {
        val wanted = Learner.topicsFor(kind.name, step)
        for (topic in wanted) {
            val matches = learned.filter { it.topic == topic }
            if (matches.isEmpty()) continue
            // The first repo added wins: use its lines before any later repo's.
            val firstRepo = matches.first().repo
            val fromFirst = matches.filter { it.repo == firstRepo }
            val s = fromFirst[turn % fromFirst.size]
            return Idea(text, s.text, s.repo)
        }
        for (topic in wanted) {
            val matches = builtInTips.filter { it.topic == topic }
            if (matches.isNotEmpty()) return Idea(text, matches[random.nextInt(matches.size)].text, null)
        }
        return Idea(text, tips.getValue(kind)[(step - 1).coerceAtMost(tips.getValue(kind).size - 1)], null)
    }

    private fun <T> pick(list: List<T>): T = list[random.nextInt(list.size)]

    private fun isFuture(s: String): Boolean {
        val l = s.lowercase()
        return listOf("space", "planet", "starship", "ship's", "robot", "android", "future", "cyber", "alien", "galaxy", "station")
            .any { l.contains(it) }
    }

    // ---------- World ----------

    private val settings = listOf(
        "a river town built on stilts", "a mining camp cut into a cliff", "a walled city that shuts its gates at dusk",
        "a farming valley that floods every spring", "a port where three languages are spoken",
        "a hill fort that guards the only pass", "a market town on a crossroads", "an island you can only reach at low tide",
        "a forest village that moves with the seasons", "a desert well-town where water is money",
    )
    private val futureSettings = listOf(
        "a mining station on a cold moon", "a city ship that has not landed in a hundred years",
        "a farming dome on a dry planet", "a trading post at the edge of mapped space",
        "a repair dock where nobody owns their own tools", "a sunken city under a frozen sea",
    )
    private val features = listOf(
        "Everyone wears the mark of their trade on their sleeve",
        "The oldest building is a bell tower no one is allowed to ring",
        "Bread is baked once a week, by everyone, in one shared oven",
        "Strangers must give a gift before they may sleep inside",
        "Children learn to swim before they learn to read",
        "A map of the whole place is painted on the floor of the meeting hall",
        "Nobody may build higher than the old wall",
        "The streets are named after people who broke the law",
        "Every door is painted the colour of the family behind it",
        "Old debts are written on the walls and crossed out when paid",
    )
    private val troubles = listOf(
        "food runs short every winter, and two families blame each other",
        "the ruler's heir has gone missing",
        "a new road will bring trade, but also soldiers",
        "the water is running out, and only the council knows",
        "an old debt to the neighbours is about to be called in",
        "a stranger has bought the land under the oldest homes",
        "the people who keep it running are not allowed to vote",
        "a sickness only hits those who leave and come back",
    )

    private fun world(name: String, future: Boolean): String =
        "$name is ${pick(if (future) futureSettings else settings)}. ${pick(features)}. The trouble: ${pick(troubles)}."

    // ---------- Person ----------

    private val wants = listOf(
        "to win back the family farm", "to be picked for the guard", "to find the brother who left",
        "to pay off a debt nobody else knows about", "to be left alone", "to lead, just once",
        "to make the thing their mother never finished", "to leave home for good",
    )
    private val lies = listOf(
        "Asking for help makes you weak", "I only matter when I win", "If I care, I will lose it",
        "Rules keep people safe", "Nobody stays", "I have to fix it alone",
    )
    private val secrets = listOf(
        "they started the fire everyone talks about", "they can't read, and hide it well",
        "they still write to someone who died", "they were paid to make a friend", "they are not from here at all",
        "they kept something that was meant to be burned",
    )

    private fun person(name: String): String =
        "$name wants ${pick(wants)}. The lie they believe: \"${pick(lies)}.\" Their secret: ${pick(secrets)}."

    // ---------- Thing ----------

    private class ThingKind(val word: String, val looks: List<String>)

    private val thingKinds = listOf(
        ThingKind("weapon", listOf("a short blade with a cracked bone handle", "a spear that is always cold to touch", "a bow strung with grey hair", "a hammer too light for its size")),
        ThingKind("relic", listOf("a stone ring that is always warm", "a glass bead with a moving light inside", "a saint's tooth in a silver box", "a key with no lock left in the world")),
        ThingKind("book", listOf("a book whose last page is always blank", "a ledger written in two hands", "a map that redraws itself overnight")),
        ThingKind("tool", listOf("a compass that points to whoever you miss most", "a lantern that only lights for the truth", "a needle that never breaks")),
    )
    private val futureLooks = listOf("a pistol grown from coral", "a cracked visor that sees heat", "a data key on a cord of copper wire")
    private val does = listOf(
        "it cuts through any lock", "it shows where its owner is needed", "it stops one blow, then must rest",
        "it lets its owner hear lies", "it calls back anything it touched", "it burns away one memory of pain",
        "it makes its owner unseen while they stand still",
    )
    private val whyOnlyThem = listOf(
        "it was made from their own blood", "it remembers their voice", "they made the promise it was forged for",
        "it was the last gift of someone they loved", "it only answers to the one who broke it before",
        "they share the same scar",
    )
    private val costs = listOf(
        "a day of their memory", "warmth: their hands stay cold for an hour", "one true thing they must say aloud",
        "a drop of blood", "a night with no sleep", "it grows heavier every time",
    )

    private fun thing(answer: String, owner: String?, future: Boolean): String {
        val a = answer.lowercase()
        val kind = thingKinds.firstOrNull { a.contains(it.word) } ?: pick(thingKinds)
        val look = if (future && random.nextBoolean()) pick(futureLooks) else pick(kind.looks)
        val who = owner ?: "its one owner"
        return "${look.replaceFirstChar { it.uppercase() }}. What it does: ${pick(does)}. " +
            "Only $who can use it, because ${pick(whyOnlyThem)}. Each use costs ${pick(costs)}."
    }

    // ---------- Magic, one step at a time ----------

    private val magic = listOf(
        listOf(
            "It lets a person move water they can see.", "It lets a person borrow strength from a tree they touch.",
            "It lets a person speak into one other mind at a time.", "It lets a person mend broken things, not living ones.",
            "It lets a person store heat in stone and let it out later.", "It lets a person see where an object was made.",
        ),
        listOf(
            "It cannot bring back the dead.", "It cannot work on anything the user has not touched.",
            "It cannot be used twice on the same thing in one day.", "It cannot work in the dark.",
            "It cannot touch metal.", "It cannot change a person's mind, only what they see.",
        ),
        listOf(
            "Each use costs one memory, chosen at random.", "Each use takes warmth from the user's body.",
            "Each use ages the user by a day.", "Each use must be paid back with an hour of silence.",
            "Each use leaves a mark on the skin that never fades.", "Each use weakens the next one until the user sleeps.",
        ),
        listOf(
            "If it goes wrong, the power turns back on the user.", "If it goes wrong, it pulls from the nearest living thing instead.",
            "If it goes wrong, the user forgets their own name for a day.", "If it goes wrong, everything nearby is frozen in place.",
            "If it goes wrong, the user cannot use it again until spring.", "If it goes wrong, someone far away feels the cost.",
        ),
    )

    // ---------- Story, three beats ----------

    private fun story(step: Int, hero: String?): String {
        val h = hero ?: "your main person"
        return when (step) {
            1 -> "It starts when $h ${pick(starts)}."
            2 -> "It turns around when ${pick(turns).replace("{h}", h)}."
            else -> "It ends when $h ${pick(ends)}."
        }
    }

    private val starts = listOf(
        "finds a letter that was never sent", "breaks a rule to save a stranger", "is blamed for something they did not do",
        "loses the one thing they cared for", "is asked to carry a message no one else will", "sees something they were never meant to see",
    )
    private val turns = listOf(
        "{h} learns the friend they trusted started it all", "the thing {h} wanted turns out to be the trap",
        "{h} has to choose between home and the truth", "the rules of the magic turn against {h}",
        "{h} finally asks for help, and it costs them", "the enemy turns out to want the same thing",
    )
    private val ends = listOf(
        "keeps the promise made at the start, at a price", "gives up the thing they wanted most, and is free",
        "uses the magic's limit, not its power, to win", "tells the truth, and the town has to choose",
        "goes home, but home has changed", "lets someone else finish what they started",
    )

    // ---------- Built-in craft tips (used until the user adds a repo) ----------

    private val tips = mapOf(
        Kind.WORLD to listOf("Give each place a cause, a result, and a trouble."),
        Kind.PERSON to listOf("Give them a lie they believe. It shapes what they want."),
        Kind.THING to listOf("Say what it can do, what it cannot do, and what it costs."),
        Kind.MAGIC to listOf(
            "Readers trust magic they understand. Keep what it does clear.",
            "What magic cannot do drives the story more than what it can.",
            "Add one clear cost before adding more rules.",
            "Every power needs a way to fail.",
        ),
        Kind.STORY to listOf(
            "Make a promise at the start that the ending will keep.",
            "Show progress the reader can see.",
            "Let the ending pay off the plot, the person, and the magic together.",
        ),
    )
}
