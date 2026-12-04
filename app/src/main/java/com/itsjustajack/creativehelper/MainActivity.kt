package com.itsjustajack.creativehelper

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import com.itsjustajack.creativehelper.ui.App
import com.itsjustajack.creativehelper.ui.MainViewModel
import com.itsjustajack.creativehelper.ui.theme.CreativeHelperTheme

class MainActivity : ComponentActivity() {
    private val vm: MainViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        // JGit looks for a home folder; point it at the app's private storage.
        System.setProperty("user.home", filesDir.absolutePath)
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent { CreativeHelperTheme { App(vm) } }
    }
}
