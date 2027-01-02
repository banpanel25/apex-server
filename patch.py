import urllib.request

# shortcut: builds on the earlier patch at a pinned commit; merge into one file when it next needs editing.
exec(urllib.request.urlopen('https://raw.githubusercontent.com/banpanel25/apex-server/165b061c5edf2eb3cd885422ab10bfcb80a994bc/patch.py').read().decode())

D = A + 'ui/screens/detail/'

# Console: All / Warnings / Errors, search, pause and copy
open(D + 'ConsoleFilter.kt', 'w').write(r'''package com.devwithzachary.mineserve.ui.screens.detail

private val COLOUR_CODES = Regex("\u001B\\[[0-9;?]*[ -/]*[@-~]|\u00A7.")
private val WARNING = Regex("\\bWARN(ING)?\\b")
private val ERROR = Regex("\\b(ERROR|SEVERE|FATAL)\\b|Exception|^\\s+at |^Caused by")

fun plainLog(line: String): String = COLOUR_CODES.replace(line, "")

// level: 0 = all, 1 = warnings, 2 = errors
fun filterLog(lines: List<String>, query: String, level: Int): List<String> = lines.filter {
    val text = plainLog(it)
    (level == 0 || (if (level == 1) WARNING else ERROR).containsMatchIn(text)) &&
        text.contains(query.trim(), ignoreCase = true)
}
''')

c = D + 'ConsoleTab.kt'
sub(c, 'import android.content.Context\n', '''import android.content.Context
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
''')
sub(c, '    var commandText by remember { mutableStateOf("") }\n', '''    var commandText by remember { mutableStateOf("") }
    var query by remember { mutableStateOf("") }
    var level by remember { mutableStateOf(0) }
    var searching by remember { mutableStateOf(false) }
    var paused by remember { mutableStateOf<List<String>?>(null) }
''')
sub(c, '''        ConsoleTerminalPane(
            lines = logLines,''', r'''        val shownLines = filterLog(paused ?: logLines, query, level)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            listOf("All", "Warnings", "Errors").forEachIndexed { index, label ->
                FilterChip(selected = level == index, onClick = { level = index }, label = { Text(label) })
            }
            FilterChip(
                selected = searching,
                onClick = { searching = !searching; query = "" },
                label = { Text("Search") }
            )
            FilterChip(
                selected = paused != null,
                onClick = { paused = if (paused == null) logLines else null },
                label = { Text(if (paused == null) "Pause" else "Resume") }
            )
            FilterChip(
                selected = false,
                onClick = {
                    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                    val text = shownLines.joinToString("\n") { plainLog(it) }
                    clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Server console", text))
                    android.widget.Toast.makeText(context, "Copied ${shownLines.size} lines", android.widget.Toast.LENGTH_SHORT).show()
                },
                label = { Text("Copy") }
            )
        }
        if (searching) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                singleLine = true,
                placeholder = { Text("Search console") },
                modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp)
            )
        }
        ConsoleTerminalPane(
            lines = shownLines,
            emptyPlaceholder = if (logLines.isEmpty()) "Server output will appear here..." else "No matching lines",''')

# Force Kill (with a confirmation) in the server menu
sub(A + 'ui/MainViewModel.kt', '    fun sendCommand(serverId: String, command: String) {', '''    fun killServer(serverId: String) {
        viewModelScope.launch { processManager.forceStopAndCleanup(serverId) }
    }

    fun sendCommand(serverId: String, command: String) {''')
sub(A + 'MainActivity.kt', 'onStopServer = { viewModel.stopServer(server.id) },', '''onStopServer = { viewModel.stopServer(server.id) },
                        onKillServer = { viewModel.killServer(server.id) },''')

s = D + 'ServerDetailScreen.kt'
sub(s, '    onStopServer: () -> Unit,\n', '    onStopServer: () -> Unit,\n    onKillServer: () -> Unit = {},\n')
sub(s, '    var showOverflowMenu by remember { mutableStateOf(false) }\n', '''    var showOverflowMenu by remember { mutableStateOf(false) }
    var confirmKill by remember { mutableStateOf(false) }
    if (confirmKill) {
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { confirmKill = false },
            title = { Text("Force kill?") },
            text = { Text("Use this only when the server is frozen. Progress since the last save is lost.") },
            confirmButton = {
                androidx.compose.material3.TextButton(onClick = { confirmKill = false; onKillServer() }) { Text("Kill") }
            },
            dismissButton = {
                androidx.compose.material3.TextButton(onClick = { confirmKill = false }) { Text("Cancel") }
            }
        )
    }
''')
sub(s, '''                            HorizontalDivider(color = colorScheme.outlineVariant)
                            DropdownMenuItem(''', '''                            if (isActive) {
                                DropdownMenuItem(
                                    text = { Text("Force Kill", color = colorScheme.error) },
                                    onClick = {
                                        showOverflowMenu = false
                                        confirmKill = true
                                    }
                                )
                            }
                            HorizontalDivider(color = colorScheme.outlineVariant)
                            DropdownMenuItem(''')

# Online dot pulses
sub(s, 'package com.devwithzachary.mineserve.ui.screens.detail\n', '''package com.devwithzachary.mineserve.ui.screens.detail

import androidx.compose.animation.core.*
import androidx.compose.ui.graphics.graphicsLayer
''')
sub(s, '''                            Box(
                                modifier = Modifier
                                    .size(7.dp)''', '''                            val pulse = if (status == ServerStatus.RUNNING) {
                                rememberInfiniteTransition(label = "online").animateFloat(
                                    initialValue = 0.3f,
                                    targetValue = 1f,
                                    animationSpec = infiniteRepeatable(tween(900), RepeatMode.Reverse),
                                    label = "dot"
                                )
                            } else {
                                null
                            }
                            Box(
                                modifier = Modifier
                                    .graphicsLayer { alpha = pulse?.value ?: 1f }
                                    .size(7.dp)''')
