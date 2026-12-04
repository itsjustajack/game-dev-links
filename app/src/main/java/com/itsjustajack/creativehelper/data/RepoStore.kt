package com.itsjustajack.creativehelper.data

import com.itsjustajack.creativehelper.engine.Learner
import org.eclipse.jgit.api.Git
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Repos the user pasted in, kept in the app's private storage.
 *
 * Cloning uses JGit on the phone, with no login and no token. After a clone the app
 * deletes everything that is not a text file (and the .git folder), learns short lines
 * from what is left, and from then on works offline. Nothing from a repo is ever run.
 */
class RepoStore(private val dir: File) {

    private val reposDir get() = File(dir, "repos")
    private val indexFile get() = File(dir, "repos.json")

    class BadLink : Exception()

    fun list(): List<AddedRepo> {
        if (!indexFile.exists()) return emptyList()
        return runCatching {
            val a = JSONArray(indexFile.readText())
            List(a.length()) {
                val o = a.getJSONObject(it)
                AddedRepo(o.getString("slug"), o.getString("url"), o.getInt("textFiles"), o.getLong("addedAt"))
            }
        }.onFailure { android.util.Log.w("CreativeHelper", "Repo list could not be read", it) }
            .getOrDefault(emptyList()).sortedBy { it.addedAt }
    }

    private fun writeList(repos: List<AddedRepo>) {
        dir.mkdirs()
        val a = JSONArray()
        repos.forEach {
            a.put(JSONObject().put("slug", it.slug).put("url", it.url)
                .put("textFiles", it.textFiles).put("addedAt", it.addedAt))
        }
        indexFile.writeText(a.toString())
    }

    /** Learned lines for every repo, first-added repo first, so it wins when repos disagree. */
    fun snippets(): List<Snippet> = list().flatMap { repo ->
        val f = File(folderFor(repo.slug), SNIPPETS)
        if (!f.exists()) return@flatMap emptyList()
        runCatching {
            val a = JSONArray(f.readText())
            List(a.length()) {
                val o = a.getJSONObject(it)
                Snippet(o.getString("t"), o.getString("s"), repo.slug.substringAfter('/'))
            }
        }.onFailure { android.util.Log.w("CreativeHelper", "Learned lines for ${repo.slug} could not be read", it) }
            .getOrDefault(emptyList())
    }

    /** Clones a public repo. Blocking: call from a background thread. */
    fun add(link: String): AddedRepo {
        val parsed = parseLink(link) ?: throw BadLink()
        val (url, slug) = parsed
        list().firstOrNull { it.slug.equals(slug, ignoreCase = true) }?.let { return it }

        val target = folderFor(slug)
        target.deleteRecursively()
        target.parentFile?.mkdirs()
        android.util.Log.i("CreativeHelper", "Clone started: $url")
        try {
            Git.cloneRepository()
                .setTimeout(60)
                .setDepth(1)
                .setProgressMonitor(JGitSetup.LogProgress())
                .setURI(url)
                .setDirectory(target)
                .setCloneAllBranches(false)
                .setCloneSubmodules(false)
                .call()
                .close()
            android.util.Log.i("CreativeHelper", "Clone finished: $url")
        } catch (e: Throwable) {
            android.util.Log.w("CreativeHelper", "Clone failed for $url", e)
            target.deleteRecursively()
            throw BadLink()
        }

        // Keep only text. Delete .git, node_modules, pictures, videos, .apk files and anything over 1 MB.
        val snippets = mutableListOf<Snippet>()
        val seen = HashSet<String>()
        var count = 0
        target.walkTopDown()
            .onEnter { it == target || it.name !in Learner.SKIP_DIRS }
            .filter { it.isFile }
            .forEach { f ->
                if (Learner.isTextFile(f.name, f.length())) {
                    count++
                    if (Learner.isStoryFile(f.name)) Learner.learn(f.readText(), slug, snippets, seen)
                } else {
                    f.delete()
                }
            }
        Learner.SKIP_DIRS.forEach { name ->
            target.walkTopDown().filter { it.isDirectory && it.name == name }.toList()
                .forEach { it.deleteRecursively() }
        }

        val a = JSONArray()
        snippets.forEach { a.put(JSONObject().put("t", it.topic).put("s", it.text)) }
        File(target, SNIPPETS).writeText(a.toString())

        val repo = AddedRepo(slug, url, count, System.currentTimeMillis())
        writeList(list() + repo)
        return repo
    }

    fun remove(slug: String) {
        folderFor(slug).deleteRecursively()
        writeList(list().filterNot { it.slug == slug })
    }

    private fun folderFor(slug: String) = File(reposDir, slug.replace('/', '_'))

    companion object {
        private const val SNIPPETS = ".learned.json"

        /** Accepts github.com/owner/name links. Returns the clone URL and "owner/name". */
        fun parseLink(raw: String): Pair<String, String>? {
            var s = raw.trim().removeSuffix("/").removeSuffix(".git")
            if (s.startsWith("github.com/")) s = "https://$s"
            if (s.startsWith("http://")) s = "https://" + s.removePrefix("http://")
            val m = Regex("""^https://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?:/.*)?$""")
                .matchEntire(s) ?: return null
            val owner = m.groupValues[1]
            val name = m.groupValues[2].removeSuffix(".git")
            if (name.isBlank() || owner.isBlank()) return null
            return "https://github.com/$owner/$name.git" to "$owner/$name"
        }
    }
}
