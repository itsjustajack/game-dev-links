package com.itsjustajack.creativehelper.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.itsjustajack.creativehelper.data.AddedRepo
import com.itsjustajack.creativehelper.data.Book
import com.itsjustajack.creativehelper.data.BookStore
import com.itsjustajack.creativehelper.data.Draft
import com.itsjustajack.creativehelper.data.Entry
import com.itsjustajack.creativehelper.data.Kind
import com.itsjustajack.creativehelper.data.RepoStore
import com.itsjustajack.creativehelper.data.Shelf
import com.itsjustajack.creativehelper.data.Snippet
import com.itsjustajack.creativehelper.engine.IdeaEngine
import com.itsjustajack.creativehelper.engine.Learner
import com.itsjustajack.creativehelper.engine.NameMaker
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

enum class Screen { HOME, MAKE, BOOK }

enum class Stage { QUESTION, NAME, IDEA, DONE }

data class MakeState(
    val kind: Kind,
    val step: Int = 1,
    val stage: Stage = Stage.QUESTION,
    val answer: String = "",
    val name: NameMaker.Name? = null,
    val keptName: NameMaker.Name? = null,
    val idea: IdeaEngine.Idea? = null,
    val shownIdeas: Set<String> = emptySet(),
    val shownNames: Set<String> = emptySet(),
    /** A calm, plain note, for example when a power is half built. */
    val note: String? = null,
)

sealed interface RepoStatus {
    data object Idle : RepoStatus
    data object Cloning : RepoStatus
    data object Added : RepoStatus
    data class Problem(val message: String) : RepoStatus
}

data class UiState(
    val loading: Boolean = true,
    val book: Book = Book(),
    val repos: List<AddedRepo> = emptyList(),
    val screen: Screen = Screen.HOME,
    val make: MakeState? = null,
    val quickSaved: Boolean = false,
    val repoStatus: RepoStatus = RepoStatus.Idle,
    val shelf: Shelf = Shelf.KEPT,
)

@OptIn(ExperimentalCoroutinesApi::class)
class MainViewModel(app: Application) : AndroidViewModel(app) {

    private val bookStore = BookStore(app.filesDir)
    private val repoStore = RepoStore(app.filesDir)
    private val ideas = IdeaEngine()
    private val names = NameMaker()
    private var learned: List<Snippet> = emptyList()

    /** One writer at a time, so saves never overlap. */
    private val saver = Dispatchers.IO.limitedParallelism(1)

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            val (book, repos) = withContext(Dispatchers.IO) {
                loadBuiltInKnowledge()
                learned = repoStore.snippets()
                bookStore.load() to repoStore.list()
            }
            _state.update { it.copy(loading = false, book = book, repos = repos) }
        }
    }

    /** Reads the knowledge file that ships inside the app. */
    private fun loadBuiltInKnowledge() {
        runCatching {
            val o = org.json.JSONObject(getApplication<Application>().assets.open("knowledge.json").bufferedReader().readText())
            val slop = o.getJSONArray("slop")
            Learner.setSlop(List(slop.length()) { slop.getString(it) })
            val tips = o.getJSONObject("tips")
            ideas.builtInTips = tips.keys().asSequence().flatMap { topic ->
                val a = tips.getJSONArray(topic)
                (0 until a.length()).asSequence().map {
                    val t = a.getJSONObject(it)
                    Snippet(topic, t.getString("s"), t.getString("r"))
                }
            }.toList()
        }.onFailure { android.util.Log.w("CreativeHelper", "Built-in knowledge did not load", it) }
    }

    private fun changeBook(change: (Book) -> Book) {
        _state.update { it.copy(book = change(it.book)) }
        val snapshot = _state.value.book
        viewModelScope.launch(saver) { bookStore.save(snapshot) }
    }

    // ---------- Canon ----------

    fun setCanon(text: String): Boolean {
        val t = text.trim()
        if (t.isEmpty()) return false
        changeBook { it.copy(canon = t) }
        return true
    }

    // ---------- Fast line ----------

    fun quickAdd(text: String): Boolean {
        val t = text.trim()
        if (t.isEmpty()) return false
        changeBook { it.copy(entries = it.entries + Entry(System.currentTimeMillis(), Shelf.MAYBE, "Idea", t)) }
        _state.update { it.copy(quickSaved = true) }
        return true
    }

    fun clearQuickSaved() = _state.update { it.copy(quickSaved = false) }

    // ---------- Moving around ----------

    fun goHome() = _state.update { it.copy(screen = Screen.HOME, make = null) }

    fun openBook(shelf: Shelf? = null) =
        _state.update { it.copy(screen = Screen.BOOK, make = null, shelf = shelf ?: it.shelf) }

    fun showShelf(shelf: Shelf) = _state.update { it.copy(shelf = shelf) }

    // ---------- Making ----------

    fun startMake(kind: Kind) {
        val book = _state.value.book
        val step = when (kind) {
            Kind.MAGIC -> book.magicDraft.step
            Kind.STORY -> book.storyDraft.step
            else -> 1
        }
        val note = when {
            kind == Kind.MAGIC && step > 1 -> "Finish this power first. You are on step $step."
            kind == Kind.STORY && step > 1 -> "You are part way through. This is beat $step."
            else -> null
        }
        _state.update { it.copy(screen = Screen.MAKE, make = MakeState(kind, step, note = note)) }
    }

    fun question(m: MakeState) = ideas.question(m.kind, m.step)
    fun stepTitle(m: MakeState) = ideas.stepTitle(m.kind, m.step)

    fun submitAnswer(answer: String) {
        val m = _state.value.make ?: return
        val withAnswer = m.copy(answer = answer.trim(), note = null)
        if (m.kind == Kind.WORLD || m.kind == Kind.PERSON) {
            setMake(nextNameFor(withAnswer))
        } else {
            setMake(nextIdeaFor(withAnswer))
        }
    }

    fun nextOne() {
        val m = _state.value.make ?: return
        when (m.stage) {
            Stage.NAME -> setMake(nextNameFor(m))
            Stage.IDEA -> setMake(nextIdeaFor(m))
            else -> Unit
        }
    }

    fun keepIt() {
        val m = _state.value.make ?: return
        when (m.stage) {
            Stage.NAME -> keepName(m)
            Stage.IDEA -> keepIdea(m)
            else -> Unit
        }
    }

    private fun setMake(m: MakeState) = _state.update { it.copy(make = m) }

    private fun nextNameFor(m: MakeState): MakeState {
        val n = names.next(m.kind == Kind.WORLD, _state.value.book.keptNames, m.shownNames)
            ?: return m.copy(stage = Stage.NAME, note = "No new name came up. Tap Next one to try again.", shownNames = emptySet())
        return m.copy(stage = Stage.NAME, name = n, shownNames = m.shownNames + n.name, note = null)
    }

    private fun keepName(m: MakeState) {
        val n = m.name ?: return
        changeBook { b ->
            b.copy(
                keptNames = b.keptNames + n.name,
                people = if (m.kind == Kind.PERSON) b.people + n.name else b.people,
            )
        }
        setMake(nextIdeaFor(m.copy(keptName = n)))
    }

    private fun nextIdeaFor(m: MakeState): MakeState {
        val book = _state.value.book
        val idea = ideas.idea(
            kind = m.kind, step = m.step, answer = m.answer, canon = book.canon.orEmpty(),
            name = m.keptName?.name,
            owner = book.people.takeIf { it.isNotEmpty() }?.random(),
            hero = book.people.lastOrNull(),
            learned = learned, avoid = m.shownIdeas,
        )
        return m.copy(stage = Stage.IDEA, idea = idea, shownIdeas = m.shownIdeas + idea.text, note = null)
    }

    private fun keepIdea(m: MakeState) {
        val idea = m.idea ?: return
        val now = System.currentTimeMillis()
        fun kept(title: String, text: String) =
            changeBook { it.copy(entries = it.entries + Entry(now, Shelf.KEPT, title, text)) }
        val named = m.keptName?.let { "${it.name} (say it: ${it.sayIt})" }
        when (m.kind) {
            Kind.WORLD -> { kept("Place: ${named ?: "a place"}", idea.text); done(m, "Saved to My Book, under Kept.") }
            Kind.PERSON -> { kept("Person: ${named ?: "a person"}", idea.text); done(m, "Saved to My Book, under Kept.") }
            Kind.THING -> { kept("Thing", idea.text); done(m, "Saved to My Book, under Kept.") }
            Kind.MAGIC -> buildStep(m, idea.text, 4, { it.magicDraft }, { b, d -> b.copy(magicDraft = d) }, "Magic power", "Power finished. Saved to My Book, under Kept.")
            Kind.STORY -> buildStep(m, idea.text, 3, { it.storyDraft }, { b, d -> b.copy(storyDraft = d) }, "Story", "Story finished. Saved to My Book, under Kept.")
        }
    }

    private fun buildStep(
        m: MakeState, text: String, steps: Int,
        get: (Book) -> Draft, set: (Book, Draft) -> Book, title: String, doneText: String,
    ) {
        val parts = get(_state.value.book).parts + text
        if (parts.size >= steps) {
            val label = if (m.kind == Kind.MAGIC) listOf("Can do", "Cannot do", "Costs", "If it goes wrong")
            else listOf("Starts", "Turns", "Ends")
            val body = parts.mapIndexed { i, p -> "${label[i]}: $p" }.joinToString("\n")
            changeBook { set(it, Draft()).copy(entries = it.entries + Entry(System.currentTimeMillis(), Shelf.KEPT, title, body)) }
            done(m, doneText)
        } else {
            changeBook { set(it, Draft(parts)) }
            setMake(MakeState(m.kind, step = parts.size + 1))
        }
    }

    private fun done(m: MakeState, message: String) =
        setMake(m.copy(stage = Stage.DONE, note = message))

    // ---------- My Book ----------

    fun moveToKept(id: Long) = changeBook { b ->
        b.copy(entries = b.entries.map { if (it.id == id) it.copy(shelf = Shelf.KEPT) else it })
    }

    fun removeEntry(id: Long) = changeBook { b -> b.copy(entries = b.entries.filterNot { it.id == id }) }

    // ---------- Repos ----------

    fun addRepo(link: String) {
        if (_state.value.repoStatus == RepoStatus.Cloning) return
        if (RepoStore.parseLink(link) == null) {
            _state.update { it.copy(repoStatus = RepoStatus.Problem(BAD_LINK)) }
            return
        }
        _state.update { it.copy(repoStatus = RepoStatus.Cloning) }
        viewModelScope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    repoStore.add(link)
                    learned = repoStore.snippets()
                    repoStore.list()
                }
            }
            result.onSuccess { repos -> _state.update { it.copy(repos = repos, repoStatus = RepoStatus.Added) } }
                .onFailure { e ->
                    android.util.Log.w("CreativeHelper", "Add repo failed", e)
                    val msg = if (e is RepoStore.BadLink) BAD_LINK
                    else "Something went wrong while saving it. Tap Add to try again."
                    _state.update { it.copy(repoStatus = RepoStatus.Problem(msg)) }
                }
        }
    }

    fun removeRepo(slug: String) {
        viewModelScope.launch {
            val repos = withContext(Dispatchers.IO) {
                repoStore.remove(slug)
                learned = repoStore.snippets()
                repoStore.list()
            }
            _state.update { it.copy(repos = repos, repoStatus = RepoStatus.Idle) }
        }
    }

    companion object {
        const val BAD_LINK = "That link did not work, check the link and try again."
    }
}
