package com.itsjustajack.creativehelper.data

import org.eclipse.jgit.lib.ProgressMonitor

/** Small helpers for running JGit on a phone. */
object JGitSetup {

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
        override fun showDuration(enabled: Boolean) = Unit
    }
}
