package com.itsjustajack.creativehelper

import com.itsjustajack.creativehelper.data.Kind
import com.itsjustajack.creativehelper.data.RepoStore
import com.itsjustajack.creativehelper.data.Snippet
import com.itsjustajack.creativehelper.engine.IdeaEngine
import com.itsjustajack.creativehelper.engine.Learner
import com.itsjustajack.creativehelper.engine.NameMaker
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class EngineTest {

    @Test fun nameClashRules() {
        assertTrue(NameMaker.clashes("Mara", "mara"))
        assertTrue(NameMaker.clashes("Mara", "Mira"))
        assertTrue(NameMaker.clashes("Kelvar", "Kelvoss"))
        assertFalse(NameMaker.clashes("Mara", "Tobin"))
    }

    @Test fun oneNameNeverClashesWithKept() {
        val maker = NameMaker(Random(7))
        val kept = mutableListOf<String>()
        repeat(20) {
            val n = maker.next(isPlace = it % 2 == 0, kept = kept, alreadyShown = emptyList())
            assertNotNull(n)
            assertTrue(kept.none { k -> NameMaker.clashes(n!!.name, k) })
            assertTrue(n!!.sayIt.isNotBlank())
            kept += n.name
        }
    }

    @Test fun learnerKeepsShortCraftLinesOnly() {
        val out = mutableListOf<Snippet>()
        Learner.learn(
            """
            # Magic
            - **Limitations** and costs are more interesting than powers in any magic system.
            ```
            story add system 'x'
            ```
            See https://example.com for more about magic costs and things.
            """.trimIndent(), "story-skills", out, HashSet()
        )
        assertEquals(1, out.size)
        assertEquals("magic3", out[0].topic)
        assertFalse(out[0].text.contains("*"))
    }

    @Test fun fileFilter() {
        assertTrue(Learner.isTextFile("SKILL.md", 2000))
        assertFalse(Learner.isTextFile("a.png", 2000))
        assertFalse(Learner.isTextFile("app.apk", 2000))
        assertFalse(Learner.isTextFile("big.md", 2_000_000))
    }

    @Test fun linkParsing() {
        assertEquals("danjdewhurst/story-skills", RepoStore.parseLink("https://github.com/danjdewhurst/story-skills")?.second)
        assertEquals("a/b", RepoStore.parseLink("github.com/a/b.git/")?.second)
        assertNull(RepoStore.parseLink("hello"))
        assertNull(RepoStore.parseLink("https://example.com/a/b"))
    }

    @Test fun firstAddedRepoWins() {
        val e = IdeaEngine(Random(1))
        val learned = listOf(
            Snippet("magic1", "First repo says magic must be clear to the reader.", "first"),
            Snippet("magic1", "Second repo says magic should stay a mystery always.", "second"),
        )
        val idea = e.idea(Kind.MAGIC, 1, "", "A story", null, null, null, learned, emptySet())
        assertEquals("first", idea.ruleFrom)
    }

    @Test fun thingHasOneOwnerAndOneCost() {
        val idea = IdeaEngine(Random(3)).idea(Kind.THING, 1, "a weapon", "A story", null, "Tovra", null, emptyList(), emptySet())
        assertTrue(idea.text.contains("Only Tovra can use it"))
        assertEquals(1, Regex("Each use costs").findAll(idea.text).count())
    }
}
