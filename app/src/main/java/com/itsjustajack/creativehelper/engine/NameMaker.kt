package com.itsjustajack.creativehelper.engine

import kotlin.random.Random

/**
 * Makes ONE name at a time, with how to say it. There is no list, ever.
 *
 * Follows story-skills' naming rules: each sound family has its own sounds and endings,
 * so names from one family feel related; say-it uses plain respelling with the stressed
 * part in capitals; and a new name must not clash with or look like a name already kept.
 */
class NameMaker(private val random: Random = Random.Default) {

    /** A piece of a name: how it is spelled, and how it is said. */
    private data class Part(val spell: String, val say: String)

    private class Family(val starts: List<Part>, val middles: List<Part>, val personEnds: List<Part>, val placeEnds: List<Part>)

    private fun p(vararg pairs: String) = pairs.map { val (a, b) = it.split(':'); Part(a, b) }

    private val families = listOf(
        // Hard and short: k, t, r, v. Stress on the first part.
        Family(
            starts = p("Kel:kel", "Tor:tor", "Vad:vad", "Rek:rek", "Kas:kass", "Dar:dar", "Bram:bram", "Tov:tohv"),
            middles = p("a:uh", "o:oh", "e:eh"),
            personEnds = p("rik:rik", "ven:ven", "ta:tuh", "mar:mar", "dek:dek", "ra:ruh"),
            placeEnds = p("holm:hohm", "mar:mar", "voss:voss", "rek:rek", "ford:ford", "stad:stad"),
        ),
        // Soft and flowing: l, s, n, vowels. Stress on the first part.
        Family(
            starts = p("Li:lee", "Sel:sel", "Na:nah", "Ilo:EE-loh", "Mae:may", "Seren:SEH-ren", "Ama:AH-muh", "Ione:eye-OH-nee"),
            middles = p("ri:ree", "la:luh", "ne:nay"),
            personEnds = p("sa:suh", "wen:wen", "lie:lee", "ra:ruh", "nis:niss", "el:el"),
            placeEnds = p("sae:say", "lune:loon", "mere:meer", "dell:dell", "wyn:win", "shore:shor"),
        ),
        // Warm and round: m, b, d, u. Stress on the first part.
        Family(
            starts = p("Oba:OH-buh", "Mun:moon", "Dua:DOO-uh", "Ku:koo", "Bem:bem", "Ado:AH-doh", "Zu:zoo", "Ena:EH-nuh"),
            middles = p("bu:boo", "di:dee", "mo:moh"),
            personEnds = p("ko:koh", "da:duh", "mi:mee", "ru:roo", "bo:boh", "ye:yay"),
            placeEnds = p("du:doo", "kum:koom", "bara:BAH-ruh", "ndi:ndee", "lo:loh", "mba:mbah"),
        ),
    )

    data class Name(val name: String, val sayIt: String)

    /**
     * Makes one name that does not clash with [kept] or repeat one in [alreadyShown].
     * Returns null only if no fresh name could be found (very rare).
     */
    fun next(isPlace: Boolean, kept: Collection<String>, alreadyShown: Collection<String>): Name? {
        repeat(200) {
            val n = make(isPlace)
            if (alreadyShown.any { it.equals(n.name, ignoreCase = true) }) return@repeat
            if (kept.none { clashes(n.name, it) }) return n
        }
        return null
    }

    private fun make(isPlace: Boolean): Name {
        val f = families[random.nextInt(families.size)]
        val parts = buildList {
            add(f.starts.random(random))
            if (random.nextInt(3) == 0) add(f.middles.random(random))
            add((if (isPlace) f.placeEnds else f.personEnds).random(random))
        }
        val spelled = parts.joinToString("") { it.spell }
            .lowercase().replaceFirstChar { it.uppercase() }
            .replace(Regex("(.)\\1\\1"), "$1$1")
        // Stress the first part: it is written in capitals.
        val say = parts.mapIndexed { i, part ->
            if (i == 0) part.say.uppercase() else part.say.lowercase()
        }.joinToString("-")
        return Name(spelled, say)
    }

    companion object {
        /**
         * True when two names are the same or too easy to mix up, using story-skills' collision rule:
         * same name, same first four letters, or same first letter and only one letter different
         * (two when both names are five letters or longer).
         */
        fun clashes(a: String, b: String): Boolean {
            val x = a.lowercase().trim()
            val y = b.lowercase().trim()
            if (x.isEmpty() || y.isEmpty()) return false
            if (x == y) return true
            if (x.length >= 4 && y.length >= 4 && x.take(4) == y.take(4)) return true
            if (x[0] != y[0]) return false
            val limit = if (x.length >= 5 && y.length >= 5) 2 else 1
            return editDistance(x, y) <= limit
        }

        fun editDistance(a: String, b: String): Int {
            val d = IntArray(b.length + 1) { it }
            for (i in 1..a.length) {
                var prev = d[0]
                d[0] = i
                for (j in 1..b.length) {
                    val tmp = d[j]
                    d[j] = minOf(d[j] + 1, d[j - 1] + 1, prev + if (a[i - 1] == b[j - 1]) 0 else 1)
                    prev = tmp
                }
            }
            return d[b.length]
        }
    }
}
