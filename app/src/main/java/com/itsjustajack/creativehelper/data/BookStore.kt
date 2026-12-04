package com.itsjustajack.creativehelper.data

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Saves My Book to one small file in the app's private storage.
 * Every change is written straight away, so there is no save button.
 * The file is written to a temp file first, then swapped in, so a crash never leaves half a book.
 */
class BookStore(private val dir: File) {

    private val file get() = File(dir, "book.json")

    fun load(): Book {
        val f = file
        if (!f.exists()) return Book()
        return try {
            fromJson(JSONObject(f.readText()))
        } catch (e: Exception) {
            android.util.Log.w("CreativeHelper", "My Book could not be read; kept a copy and started fresh", e)
            // Keep the broken copy so nothing is lost, and start fresh.
            f.copyTo(File(dir, "book-broken-${System.currentTimeMillis()}.json"), overwrite = true)
            Book()
        }
    }

    fun save(book: Book) {
        dir.mkdirs()
        val tmp = File(dir, "book.json.tmp")
        tmp.writeText(toJson(book).toString())
        if (!tmp.renameTo(file)) {
            file.writeText(tmp.readText())
            tmp.delete()
        }
    }

    companion object {
        fun toJson(b: Book): JSONObject = JSONObject().apply {
            put("canon", b.canon ?: JSONObject.NULL)
            put("entries", JSONArray().apply {
                b.entries.forEach {
                    put(JSONObject().put("id", it.id).put("shelf", it.shelf.name)
                        .put("title", it.title).put("text", it.text))
                }
            })
            put("keptNames", JSONArray(b.keptNames))
            put("people", JSONArray(b.people))
            put("magicDraft", JSONArray(b.magicDraft.parts))
            put("storyDraft", JSONArray(b.storyDraft.parts))
        }

        fun fromJson(o: JSONObject): Book {
            fun strings(key: String): List<String> {
                val a = o.optJSONArray(key) ?: return emptyList()
                return List(a.length()) { a.getString(it) }
            }
            val ea = o.optJSONArray("entries") ?: JSONArray()
            val entries = List(ea.length()) {
                val e = ea.getJSONObject(it)
                Entry(
                    id = e.getLong("id"),
                    shelf = runCatching { Shelf.valueOf(e.getString("shelf")) }.getOrDefault(Shelf.MAYBE),
                    title = e.optString("title"),
                    text = e.optString("text"),
                )
            }
            return Book(
                canon = if (o.isNull("canon")) null else o.optString("canon").ifBlank { null },
                entries = entries,
                keptNames = strings("keptNames"),
                people = strings("people"),
                magicDraft = Draft(strings("magicDraft")),
                storyDraft = Draft(strings("storyDraft")),
            )
        }
    }
}
