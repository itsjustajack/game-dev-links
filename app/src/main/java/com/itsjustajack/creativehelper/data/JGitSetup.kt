package com.itsjustajack.creativehelper.data

import org.eclipse.jgit.lib.Config
import org.eclipse.jgit.lib.ProgressMonitor
import org.eclipse.jgit.storage.file.FileBasedConfig
import org.eclipse.jgit.util.FS
import org.eclipse.jgit.util.SystemReader

/**
 * Makes JGit safe on a phone. A phone has no git install and no git config files,
 * and JGit's search for them can stall, so it is given empty in-memory configs instead.
 */
object JGitSetup {
    @Volatile private var done = false

    fun install() {
        if (done) return
        SystemReader.setInstance(object : SystemReader.Delegate(SystemReader.getInstance()) {
            override fun openSystemConfig(parent: Config?, fs: FS?): FileBasedConfig = Empty(parent, fs)
            override fun openUserConfig(parent: Config?, fs: FS?): FileBasedConfig = Empty(parent, fs)
            override fun openJGitConfig(parent: Config?, fs: FS?): FileBasedConfig = Empty(parent, fs)
        })
        done = true
    }

    private class Empty(parent: Config?, fs: FS?) : FileBasedConfig(parent, null, fs) {
        override fun load() = Unit
        override fun save() = Unit
        override fun isOutdated() = false
    }

    /** Writes clone progress to the log, so a slow clone can be told apart from a stuck one. */
    class LogProgress : ProgressMonitor {
        private var task = ""
        private var total = 0
        private var done = 0
        private var lastPct = -1
        override fun start(totalTasks: Int) = Unit
        override fun beginTask(title: String?, totalWork: Int) {
            task = title.orEmpty(); total = totalWork; done = 0; lastPct = -1
            android.util.Log.i("CreativeHelper", "Clone: $task")
        }
        override fun update(completed: Int) {
            done += completed
            if (total > 0) {
                val pct = done * 100 / total
                if (pct / 25 != lastPct / 25) { lastPct = pct; android.util.Log.i("CreativeHelper", "Clone: $task $pct%") }
            }
        }
        override fun endTask() = Unit
        override fun isCancelled() = false
    }
}
