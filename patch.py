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

# Claude connection: an MCP endpoint on the web panel (POST /mcp/<key>)
open(A+'admin/web/ClaudeLink.kt','w').write(r'''package com.devwithzachary.mineserve.admin.web

import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import org.json.JSONArray
import org.json.JSONObject

object ClaudeLink {
    // Secret part of the link. Changing the panel password revokes it.
    fun key(password: String): String? {
        if (password.length < 12) return null
        return MessageDigest.getInstance("SHA-256").digest("claude:$password".toByteArray())
            .take(16).joinToString("") { "%02x".format(it) }
    }

    // Accounts and sessions stay off limits, so a leaked link cannot create a lasting login.
    fun allowed(method: String, path: String): Boolean {
        val route = path.substringBefore('?')
        return method in setOf("GET", "POST", "DELETE") &&
            route.startsWith("/api/") &&
            path.none { it.isWhitespace() || it.isISOControl() } &&
            "//" !in route && ".." !in route && "%" !in route &&
            route.removePrefix("/api/").substringBefore('/') !in setOf("users", "sessions", "login", "logout", "me")
    }

    private const val HELP = "Control the APEX SERVER Android app. Ask the person before anything that deletes, " +
        "restores, resets, bans or overwrites. Take a backup before editing files. Routes ({id} comes from GET /api/servers):\n" +
        "GET /api/servers, GET /api/servers/{id}, GET /api/system\n" +
        "POST /api/servers/{id}/start | stop | restart | delete\n" +
        "GET /api/servers/{id}/console?limit=200, POST same {\"command\":\"say hi\"}\n" +
        "GET /api/servers/{id}/settings, POST same {\"server\":{},\"properties\":{}}\n" +
        "GET /api/servers/{id}/players, POST /api/servers/{id}/players/whitelist|ops|ban|ban-ip|kick {\"action\":\"add\",\"name\":\"\"}\n" +
        "GET /api/servers/{id}/files?path=, GET .../files/read?path=, POST .../files/write {path,content}, " +
        "create|mkdir {path,name,content}, delete|duplicate|unzip {path}, rename {path,newName}\n" +
        "GET /api/servers/{id}/plugins, GET .../plugins/search?q=, POST .../plugins/install {projectId}, toggle|delete {fileName}\n" +
        "GET /api/servers/{id}/backups, POST .../backups/create {isWorldOnly}, restore|delete {fileName}\n" +
        "GET /api/servers/{id}/performance | world | network | automation | discord"

    // Returns null for notifications, which get no reply.
    fun handle(body: String, call: (String, String, String) -> String): String? {
        val request = runCatching { JSONObject(body) }.getOrNull()
            ?: return error(JSONObject.NULL, -32700, "Parse error")
        if (!request.has("id")) return null
        val id = request.get("id")
        val params = request.optJSONObject("params") ?: JSONObject()
        val result = when (request.optString("method")) {
            "initialize" -> JSONObject()
                .put("protocolVersion", params.optString("protocolVersion", "2025-03-26"))
                .put("capabilities", JSONObject().put("tools", JSONObject()))
                .put("serverInfo", JSONObject().put("name", "APEX SERVER").put("version", "1"))
            "ping" -> JSONObject()
            "tools/list" -> JSONObject().put("tools", JSONArray().put(tool()))
            "tools/call" -> {
                val args = params.optJSONObject("arguments") ?: JSONObject()
                val method = args.optString("method", "GET").uppercase()
                val path = args.optString("path")
                var failed = false
                val text = if (!allowed(method, path)) {
                    failed = true
                    "That request is not allowed."
                } else {
                    runCatching { call(method, path, args.optString("body")) }
                        .getOrElse { failed = true; "Request failed: ${it.message}" }
                }
                JSONObject().put("isError", failed)
                    .put("content", JSONArray().put(JSONObject().put("type", "text").put("text", text)))
            }
            else -> return error(id, -32601, "Method not found")
        }
        return JSONObject().put("jsonrpc", "2.0").put("id", id).put("result", result).toString()
    }

    private fun error(id: Any, code: Int, message: String) = JSONObject().put("jsonrpc", "2.0").put("id", id)
        .put("error", JSONObject().put("code", code).put("message", message)).toString()

    private fun tool(): JSONObject {
        fun text(about: String) = JSONObject().put("type", "string").put("description", about)
        return JSONObject().put("name", "apex_server").put("description", HELP)
            .put("annotations", JSONObject().put("destructiveHint", true))
            .put("inputSchema", JSONObject().put("type", "object")
                .put("properties", JSONObject()
                    .put("method", text("GET, POST or DELETE"))
                    .put("path", text("Route starting with /api/"))
                    .put("body", text("JSON body for POST")))
                .put("required", JSONArray().put("method").put("path")))
    }

    fun request(port: Int, token: String, method: String, path: String, body: String): String {
        val connection = URL("http://127.0.0.1:$port$path").openConnection() as HttpURLConnection
        try {
            connection.requestMethod = method
            connection.connectTimeout = 10_000
            connection.readTimeout = 120_000
            connection.setRequestProperty("Authorization", "Bearer $token")
            if (method == "POST") {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toByteArray()) }
            }
            val status = connection.responseCode
            val stream = if (status < 400) connection.inputStream else connection.errorStream
            val buffer = CharArray(60_000)
            var size = 0
            stream?.reader()?.use { reader ->
                while (size < buffer.size) {
                    val count = reader.read(buffer, size, buffer.size - size)
                    if (count < 0) break
                    size += count
                }
            }
            return "HTTP $status\n" + String(buffer, 0, size)
        } finally {
            connection.disconnect()
        }
    }
}
''')

v=A+'admin/web/WebAdminServer.kt'
sub(v,'''            // Public Endpoint: Login
''','''            if (path.startsWith("/mcp/")) {
                handleClaude(out, path, method, body)
                return
            }

            // Public Endpoint: Login
''')
sub(v,'''    private fun handleUserAndSessionRoutes(''','''    private fun handleClaude(out: OutputStream, path: String, method: String, body: String) {
        fun reply(code: Int, status: String, json: String) =
            sendResponse(out, code, status, "application/json", json.toByteArray(Charsets.UTF_8))
        val cfg = configProvider()
        val key = ClaudeLink.key(cfg.password)
        val given = path.removePrefix("/mcp/").toByteArray()
        if (key == null || !java.security.MessageDigest.isEqual(given, key.toByteArray())) {
            return reply(404, "Not Found", "{}")
        }
        if (method != "POST") return reply(405, "Method Not Allowed", "{}")
        userRepository.ensureDefaultOwner(cfg.username, cfg.password)
        val answer = ClaudeLink.handle(body) handler@{ verb, route, payload ->
            val user = userRepository.authenticate(cfg.username, cfg.password) ?: return@handler "Panel login failed."
            val session = security.createSession(user.id, user.username, user.role, "127.0.0.1")
            try {
                ClaudeLink.request(port, session.token, verb, route, payload)
            } finally {
                security.invalidateSession(session.token)
            }
        }
        if (answer == null) reply(202, "Accepted", "") else reply(200, "OK", answer)
    }

    private fun handleUserAndSessionRoutes(''')

r=A+'ui/screens/settings/RemoteAdminScreen.kt'
s=open(r).read(); i=s.index('Text("Generate"'); mark='\n                    }\n'; j=s.index(mark,i)+len(mark)
open(r,'w').write(s[:j]+'''                    FilledTonalButton(
                        onClick = {
                            val key = com.devwithzachary.mineserve.admin.web.ClaudeLink.key(passwordInput)
                            if (key != null) {
                                val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                                clipboard.setPrimaryClip(ClipData.newPlainText("Claude link", "/mcp/$key"))
                            }
                            val note = if (key == null) "Tap Generate first" else "Claude link copied. Keep it private."
                            Toast.makeText(context, note, Toast.LENGTH_SHORT).show()
                        },
                        shape = ShapeDefaults.Small,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Copy Claude link")
                    }
'''+s[j:])
