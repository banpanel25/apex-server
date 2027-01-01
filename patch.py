import re
A='app/src/main/java/com/devwithzachary/mineserve/'
def sub(f, old, new, count=1):
    s=open(f).read(); assert s.count(old)>=1, (f,old); open(f,'w').write(s.replace(old,new,count))

sub('app/build.gradle.kts','applicationId = "com.devwithzachary.mineserve"','applicationId = "com.apexmc.server"')
sub('app/src/main/res/values/strings.xml','>MineServe</string>','>APEX SERVER</string>')
sub('app/src/main/AndroidManifest.xml','android:label="MineServe"','android:label="APEX SERVER"')
sub('app/src/main/AndroidManifest.xml','android:label="MineServe Server"','android:label="APEX SERVER"')

c=A+'ui/theme/Color.kt'
for name,val in dict(EmeraldPrimary='A855F7',EmeraldLight='C084FC',EmeraldDark='7E22CE',DiamondCyan='F59E0B',DiamondLight='FBBF24').items():
    s=open(c).read(); s,n=re.subn(rf'(val {name} = Color\(0xFF)[0-9A-F]{{6}}',rf'\g<1>{val}',s); assert n==1; open(c,'w').write(s)

# Paper only (plain, and with Geyser for Bedrock)
w=A+'ui/screens/wizard/WizardStepSoftwareSection.kt'
s=open(w).read(); s,n=re.subn(r'listOf\(\s*ServerType\.PAPER,.*?ServerType\.BEDROCK_BDS\s*\)','listOf(ServerType.PAPER, ServerType.BEDROCK_GEYSER)',s,flags=re.S); assert n==1; open(w,'w').write(s)

p='core/src/main/kotlin/com/devwithzachary/mineserve/model/ServerProperties.kt'
sub(p,'val onlineMode: Boolean = true','val onlineMode: Boolean = false')

# .tar.gz import (its MIME type contains "zip", so check the gzip header first)
m=A+'engine/ServerSoftwareManager.kt'
sub(m,'''                if (isZip) {
                    onProgress("Unpacking server archive...", 85)''','''                val isGzip = targetFile.inputStream().use { it.read() == 0x1f && it.read() == 0x8b }
                if (isGzip) {
                    onProgress("Unpacking .tar.gz backup (can take minutes)...", 85)
                    withContext(Dispatchers.IO) { importTarGz(targetFile, serverDir) }
                    return
                }
                if (isZip) {
                    onProgress("Unpacking server archive...", 85)''')
s=open(m).read().rstrip(); assert s.endswith('}')
open(m,'w').write(s[:-1]+'''
    private fun importTarGz(source: File, serverDir: File) {
        val archive = File(serverDir.parentFile, ".${serverDir.name}.tar.gz")
        val staging = File(serverDir.parentFile, ".${serverDir.name}.import")
        try {
            if (!source.renameTo(archive)) throw IOException("Unable to prepare the backup.")
            staging.mkdirs()
            val tar = ProcessBuilder("tar", "-xzf", archive.path, "-C", staging.path)
                .redirectErrorStream(true).start()
            val output = tar.inputStream.bufferedReader().readText()
            if (tar.waitFor() != 0) throw IOException("Could not unpack backup: ${output.takeLast(300)}")
            val root = staging.walkTopDown().maxDepth(4).firstOrNull { it.name == "server.properties" }?.parentFile
                ?: throw IOException("This backup has no server.properties. Back up the whole server folder.")
            root.listFiles()?.forEach { entry ->
                val target = File(serverDir, entry.name)
                target.deleteRecursively()
                if (!entry.renameTo(target)) throw IOException("Unable to move ${entry.name}")
            }
            val jar = File(serverDir, "server.jar")
            if (!jar.exists()) {
                serverDir.listFiles()?.firstOrNull { it.extension == "jar" }?.renameTo(jar)
                    ?: throw IOException("No server jar in the backup.")
            }
            val props = File(serverDir, "server.properties")
            props.writeText(props.readText().replace(Regex("(?m)^server-ip=.*$"), "server-ip="))
        } finally {
            archive.delete()
            staging.deleteRecursively()
        }
    }
}
''')

# Auto-restart after a crash
e=A+'engine/ServerProcessManager.kt'
sub(e,'''                    if (autoWakeEnabled || wasAutoSleeping) {
                        enterStandby(session.server)''','''                    val crashed = !wasAutoSleeping && !stopWasRequested && statusBeforeExit != ServerStatus.STOPPING
                    if (crashed && !autoWakeEnabled && allowCrashRestart(server.id)) {
                        val note = "\\r\\n\\u001B[31m[APEX] Server crashed. Restarting in 10 seconds...\\u001B[0m\\r\\n"
                        session.emulator.appendBytes(note.toByteArray(Charsets.UTF_8), note.length)
                        triggerRefresh(server.id)
                        updateStatus(server.id, ServerStatus.STOPPED, onStatusChanged)
                        scope.launch {
                            delay(10_000)
                            if (serverDir.exists()) startServer(session.server, serverDir, onStatusChanged)
                        }
                    } else if (autoWakeEnabled || wasAutoSleeping) {
                        enterStandby(session.server)''')
sub(e,'    fun stopServer(serverId: String) {','''    private val crashTimes = mutableMapOf<String, MutableList<Long>>()

    // At most 5 restarts in 10 minutes, so a broken server does not loop forever.
    private fun allowCrashRestart(serverId: String): Boolean {
        val now = System.currentTimeMillis()
        val times = crashTimes.getOrPut(serverId) { mutableListOf() }
        times.removeAll { now - it > 600_000 }
        if (times.size >= 5) return false
        times.add(now)
        return true
    }

    fun stopServer(serverId: String) {''')
s=open(e).read(); s,n=re.subn(r'(fun sendCommand\(serverId: String, command: String\) \{\n)',r'\1        if (command.trim().removePrefix("/") == "stop") sessions[serverId]?.stopRequested = true\n',s); assert n==1
s,n=re.subn(r'(suspend fun forceStopAndCleanup\(serverId: String\)[^\n]*\{\n)',r'\1        sessions[serverId]?.stopRequested = true\n',s); assert n==1
open(e,'w').write(s)

# CPU core limit
sub(A+'ui/screens/detail/PerformanceTab.kt','''                            Text("Apply Aikar's Flags to Server")
                        }
                    }
''','''                            Text("Apply Aikar's Flags to Server")
                        }
                    }
                    if (onUpdateServer != null) {
                        Text("CPU cores (restart to apply)")
                        Row {
                            listOf(0, 2, 4, 6).forEach { cores ->
                                androidx.compose.material3.TextButton(onClick = {
                                    val rest = server.jvmArgs.replace(Regex("\\\\s*-XX:ActiveProcessorCount=\\\\d+"), "")
                                    val limit = if (cores == 0) "" else " -XX:ActiveProcessorCount=$cores"
                                    onUpdateServer(server.copy(jvmArgs = rest + limit))
                                    Toast.makeText(context, "CPU cores: " + if (cores == 0) "all" else "$cores", Toast.LENGTH_SHORT).show()
                                }) { Text(if (cores == 0) "All" else "$cores") }
                            }
                        }
                    }
''')
