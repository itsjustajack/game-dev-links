@file:OptIn(ExperimentalMaterial3Api::class, androidx.compose.ui.ExperimentalComposeUiApi::class)

package com.itsjustajack.creativehelper.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.itsjustajack.creativehelper.data.AddedRepo
import com.itsjustajack.creativehelper.data.Entry
import com.itsjustajack.creativehelper.data.Kind
import com.itsjustajack.creativehelper.data.Shelf
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun App(vm: MainViewModel) {
    val s by vm.state.collectAsStateWithLifecycle()
    Column(Modifier.fillMaxSize().semantics { testTagsAsResourceId = true }) {
        when {
            s.loading -> Column(Modifier.fillMaxSize(), Arrangement.Center, Alignment.CenterHorizontally) {
                CircularProgressIndicator()
            }
            s.book.canon == null -> CanonScreen(onSave = vm::setCanon)
            s.screen == Screen.MAKE && s.make != null -> MakeScreen(vm, s.make!!, s.book.canon!!)
            s.screen == Screen.BOOK -> BookScreen(vm, s)
            else -> HomeScreen(vm, s)
        }
    }
}

// ---------- First run: the one Canon question ----------

@Composable
private fun CanonScreen(onSave: (String) -> Boolean) {
    var text by rememberSaveable { mutableStateOf("") }
    var hint by remember { mutableStateOf<String?>(null) }
    Scaffold { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().imePadding().padding(24.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Spacer(Modifier.height(32.dp))
            Text("What is your story about, in one short sentence?", style = MaterialTheme.typography.headlineMedium)
            Text("This becomes your Canon card: the rules your world can't break.", style = MaterialTheme.typography.bodyLarge)
            OutlinedTextField(
                value = text, onValueChange = { text = it; hint = null },
                modifier = Modifier.fillMaxWidth().testTag("canon_input"),
                minLines = 2,
                keyboardOptions = KeyboardOptions(imeAction = androidx.compose.ui.text.input.ImeAction.Done),
            )
            hint?.let { CalmNote(it) }
            Button(
                onClick = { if (!onSave(text)) hint = "Type one short sentence, then tap Start." },
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).testTag("canon_save"),
            ) { Text("Start") }
        }
    }
}

// ---------- Home ----------

@Composable
private fun HomeScreen(vm: MainViewModel, s: UiState) {
    val focus = LocalFocusManager.current
    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text("Creative Helper") },
                actions = { TextButton(onClick = { vm.openBook() }, modifier = Modifier.testTag("my_book")) { Text("My Book") } },
            )
        },
    ) { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // The fast line
            var quick by rememberSaveable { mutableStateOf("") }
            val saveQuick = { if (vm.quickAdd(quick)) { quick = ""; focus.clearFocus() } }
            OutlinedTextField(
                value = quick,
                onValueChange = { quick = it; if (s.quickSaved) vm.clearQuickSaved() },
                placeholder = { Text("Got an idea? Type it here.") },
                modifier = Modifier.fillMaxWidth().testTag("quick_input"),
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = androidx.compose.ui.text.input.ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { saveQuick() }),
                trailingIcon = {
                    TextButton(onClick = { saveQuick() }, modifier = Modifier.testTag("quick_save")) { Text("Save") }
                },
            )
            if (s.quickSaved) Text("Saved to Maybe.", color = MaterialTheme.colorScheme.primary, modifier = Modifier.testTag("quick_saved"))

            Spacer(Modifier.height(4.dp))
            BigButton("World", Icons.Filled.Place, "btn_world") { vm.startMake(Kind.WORLD) }
            BigButton("Person", Icons.Filled.Person, "btn_person") { vm.startMake(Kind.PERSON) }
            BigButton("Magic", Icons.Filled.Star, "btn_magic") { vm.startMake(Kind.MAGIC) }
            BigButton("Story", Icons.Filled.Edit, "btn_story") { vm.startMake(Kind.STORY) }
            BigButton("Thing", Icons.Filled.Build, "btn_thing") { vm.startMake(Kind.THING) }

            Spacer(Modifier.height(8.dp))
            HorizontalDivider()
            RepoArea(vm, s)
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
private fun BigButton(label: String, icon: ImageVector, tag: String, onClick: () -> Unit) {
    ElevatedCard(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth().heightIn(min = 76.dp).testTag(tag),
        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
    ) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 22.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimaryContainer, modifier = Modifier.size(28.dp))
            Spacer(Modifier.width(18.dp))
            Text(label, style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onPrimaryContainer)
        }
    }
}

@Composable
private fun RepoArea(vm: MainViewModel, s: UiState) {
    var link by rememberSaveable { mutableStateOf("") }
    val focus = LocalFocusManager.current
    Text("Add a repo to learn from", style = MaterialTheme.typography.titleMedium)
    OutlinedTextField(
        value = link, onValueChange = { link = it },
        placeholder = { Text("Paste GitHub repo link") },
        singleLine = true,
        modifier = Modifier.fillMaxWidth().testTag("repo_input"),
    )
    Button(
        onClick = { focus.clearFocus(); vm.addRepo(link); },
        enabled = s.repoStatus != RepoStatus.Cloning,
        modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp).testTag("repo_add"),
    ) { Text("Add") }
    when (val st = s.repoStatus) {
        RepoStatus.Cloning -> Row(verticalAlignment = Alignment.CenterVertically) {
            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
            Spacer(Modifier.width(10.dp))
            Text("Cloning...", modifier = Modifier.testTag("repo_status"))
        }
        RepoStatus.Added -> Text("Added", color = MaterialTheme.colorScheme.primary, modifier = Modifier.testTag("repo_status"))
        is RepoStatus.Problem -> CalmNote(st.message)
        RepoStatus.Idle -> Unit
    }
    s.repos.forEach { RepoRow(it) { vm.removeRepo(it.slug) } }
}

@Composable
private fun RepoRow(repo: AddedRepo, onRemove: () -> Unit) {
    Card(Modifier.fillMaxWidth().testTag("repo_row")) {
        Row(Modifier.padding(start = 16.dp, end = 8.dp, top = 10.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(repo.slug.substringAfter('/'), style = MaterialTheme.typography.titleMedium)
                Text("${repo.textFiles} text files", style = MaterialTheme.typography.bodyMedium)
            }
            TextButton(onClick = onRemove) { Text("Remove") }
        }
    }
}

// ---------- One make, one step at a time ----------

@Composable
private fun MakeScreen(vm: MainViewModel, m: MakeState, canon: String) {
    BackHandler { vm.goHome() }
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(m.kind.label) },
                navigationIcon = {
                    IconButton(onClick = { vm.goHome() }, modifier = Modifier.testTag("go_home")) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back to home")
                    }
                },
            )
        },
        // Keep it and Next one stay pinned at the bottom, always in reach.
        bottomBar = {
            if (m.stage == Stage.NAME || m.stage == Stage.IDEA) {
                Surface(tonalElevation = 3.dp) {
                    Box(Modifier.navigationBarsPadding().padding(horizontal = 24.dp, vertical = 14.dp)) { KeepOrNext(vm) }
                }
            }
        },
    ) { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp),
        ) {
            if (m.stage != Stage.DONE) vm.stepTitle(m)?.let {
                Text(it, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, modifier = Modifier.testTag("step_title"))
            }
            m.note?.let { if (m.stage != Stage.DONE) CalmNote(it) }
            when (m.stage) {
                Stage.QUESTION -> QuestionStep(vm.question(m)) { vm.submitAnswer(it) }
                Stage.NAME -> NameStep(m, vm)
                Stage.IDEA -> IdeaStep(m, vm, canon)
                Stage.DONE -> DoneStep(m.note ?: "Saved.", vm)
            }
        }
    }
}

@Composable
private fun QuestionStep(question: String, onAnswer: (String) -> Unit) {
    var text by rememberSaveable(question) { mutableStateOf("") }
    Text(question, style = MaterialTheme.typography.headlineMedium, modifier = Modifier.testTag("question"))
    OutlinedTextField(
        value = text, onValueChange = { text = it },
        placeholder = { Text("A few words is fine. You can leave it empty.") },
        modifier = Modifier.fillMaxWidth().testTag("answer_input"),
        minLines = 2,
    )
    Button(onClick = { onAnswer(text) }, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).testTag("show_idea")) {
        Text("Show me an idea")
    }
}

@Composable
private fun NameStep(m: MakeState, vm: MainViewModel) {
    val n = m.name
    Text(if (m.kind == Kind.WORLD) "A name for this place" else "A name for this person", style = MaterialTheme.typography.titleMedium)
    if (n != null) {
        Text(n.name, fontSize = 40.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.testTag("name_text"))
        Text("Say it: ${n.sayIt}", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.secondary, modifier = Modifier.testTag("say_it"))
    }
}

@Composable
private fun IdeaStep(m: MakeState, vm: MainViewModel, canon: String) {
    val idea = m.idea ?: return
    m.keptName?.let { Text("${it.name}  ·  say it: ${it.sayIt}", style = MaterialTheme.typography.titleMedium) }
    Card(
        Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
    ) {
        Text(idea.text, fontSize = 24.sp, lineHeight = 34.sp, modifier = Modifier.padding(20.dp).testTag("idea_text"))
    }
    val ruleLabel = idea.ruleFrom?.let { "From $it: " } ?: "Craft tip: "
    Text(ruleLabel + idea.rule, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("idea_rule"))
    Text("Fits your Canon: $canon", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
private fun KeepOrNext(vm: MainViewModel) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        Button(onClick = { vm.keepIt() }, modifier = Modifier.weight(1f).heightIn(min = 60.dp).testTag("keep_it")) { Text("Keep it") }
        OutlinedButton(onClick = { vm.nextOne() }, modifier = Modifier.weight(1f).heightIn(min = 60.dp).testTag("next_one")) { Text("Next one") }
    }
}

@Composable
private fun DoneStep(message: String, vm: MainViewModel) {
    Text(message, style = MaterialTheme.typography.headlineMedium, modifier = Modifier.testTag("done_text"))
    Button(onClick = { vm.openBook(Shelf.KEPT) }, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).testTag("open_book")) { Text("Open My Book") }
    OutlinedButton(onClick = { vm.goHome() }, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).testTag("done_home")) { Text("Go home") }
}

// ---------- My Book ----------

@Composable
private fun BookScreen(vm: MainViewModel, s: UiState) {
    BackHandler { vm.goHome() }
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My Book") },
                navigationIcon = {
                    IconButton(onClick = { vm.goHome() }, modifier = Modifier.testTag("go_home")) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back to home")
                    }
                },
            )
        },
    ) { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            CanonCard(s.book.canon.orEmpty(), vm)
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                listOf(Shelf.KEPT to "Kept", Shelf.MAYBE to "Maybe").forEachIndexed { i, (shelf, label) ->
                    SegmentedButton(
                        selected = s.shelf == shelf,
                        onClick = { vm.showShelf(shelf) },
                        shape = SegmentedButtonDefaults.itemShape(i, 2),
                        modifier = Modifier.testTag(if (shelf == Shelf.KEPT) "tab_kept" else "tab_maybe"),
                    ) { Text(label) }
                }
            }
            val items = s.book.entries.filter { it.shelf == s.shelf }.reversed()
            if (items.isEmpty()) {
                Text(
                    if (s.shelf == Shelf.KEPT) "Nothing kept yet. Tap Keep it on an idea you like."
                    else "Nothing here yet. Type an idea in the fast line on the home screen.",
                    style = MaterialTheme.typography.bodyLarge,
                )
            }
            items.forEach { EntryCard(it, vm) }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
private fun CanonCard(canon: String, vm: MainViewModel) {
    var editing by remember { mutableStateOf(false) }
    var text by remember(canon) { mutableStateOf(canon) }
    Card(
        Modifier.fillMaxWidth().testTag("canon_card"),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.tertiaryContainer),
    ) {
        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Canon", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onTertiaryContainer)
            if (editing) {
                OutlinedTextField(value = text, onValueChange = { text = it }, modifier = Modifier.fillMaxWidth())
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilledTonalButton(onClick = { if (vm.setCanon(text)) editing = false }) { Text("Done") }
                    TextButton(onClick = { text = canon; editing = false }) { Text("Leave it") }
                }
            } else {
                Text(canon, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onTertiaryContainer)
                TextButton(onClick = { editing = true }) { Text("Change it") }
            }
        }
    }
}

@Composable
private fun EntryCard(e: Entry, vm: MainViewModel) {
    Card(Modifier.fillMaxWidth().testTag("entry")) {
        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(e.title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.testTag("entry_title"))
            Text(e.text, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("entry_text"))
            if (e.shelf == Shelf.MAYBE) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilledTonalButton(onClick = { vm.moveToKept(e.id) }) { Text("Move to Kept") }
                    TextButton(onClick = { vm.removeEntry(e.id) }) { Text("Remove") }
                }
            }
        }
    }
}

/** A calm, plain message. Never red. */
@Composable
private fun CalmNote(text: String) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.tertiaryContainer), modifier = Modifier.testTag("note")) {
        Text(text, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onTertiaryContainer,
            textAlign = TextAlign.Start, modifier = Modifier.padding(14.dp))
    }
}
