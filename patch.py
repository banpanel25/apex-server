import urllib.request

# shortcut: builds on the earlier patch at a pinned commit; merge into one file when the upstream pin moves.
exec(urllib.request.urlopen('https://raw.githubusercontent.com/banpanel25/apex-server/a7c14cad925b58b1384ba8e6e648afe1c39d7513/patch.py').read().decode())

# A full server backup wraps everything in a "<server id>/" folder: unwrap it on import and on Restore
open(A + 'engine/BackupImport.kt', 'w').write(r'''package com.devwithzachary.mineserve.engine

import java.io.File
import java.io.IOException

/** Moves an unpacked backup into [serverDir], even when everything sits inside a wrapper folder. */
internal fun moveBackupIntoServer(staging: File, serverDir: File, jarName: String, strict: Boolean) {
    // Shallowest wins, so a server.properties inside a plugin folder is never mistaken for the server's
    val root = staging.walkTopDown().maxDepth(4).filter { it.name == "server.properties" }
        .minByOrNull { it.path.count { c -> c == File.separatorChar } }?.parentFile
        ?: if (strict) throw IOException("This backup has no server.properties. Back up the whole server folder.")
        else staging
    // The new server keeps its own identity
    File(root, "server_config.json").delete()
    root.listFiles()?.forEach { entry ->
        val target = File(serverDir, entry.name)
        target.deleteRecursively()
        if (!entry.renameTo(target)) throw IOException("Unable to move ${entry.name}")
    }
    if (jarName == "server.jar" && !File(serverDir, jarName).exists()) {
        val jar = serverDir.listFiles()?.firstOrNull { it.extension == "jar" }
        if (jar != null) jar.renameTo(File(serverDir, jarName))
        else if (strict) throw IOException("No server jar in the backup.")
    }
    val props = File(serverDir, "server.properties")
    if (props.exists()) props.writeText(props.readText().replace(Regex("(?m)^server-ip=.*$"), "server-ip="))
}
''')

m = A + 'engine/ServerSoftwareManager.kt'
s = open(m).read()
start = s.index('                if (isGzip) {\n')
end = s.index('                return\n            }\n\n            if (!jarUrl.isNullOrEmpty())')
s = s[:start] + '''                if (isGzip || isZip) {
                    onProgress("Unpacking backup (can take minutes)...", 85)
                    withContext(Dispatchers.IO) { importBackup(targetFile, serverDir, server.jarFileName, isGzip) }
                }
''' + s[end:]
s = s[:s.index('    private fun importTarGz(')] + '''    private fun importBackup(source: File, serverDir: File, jarName: String, isGzip: Boolean) {
        val archive = File(serverDir.parentFile, ".${serverDir.name}.archive")
        val staging = File(serverDir.parentFile, ".${serverDir.name}.import")
        try {
            if (!source.renameTo(archive)) throw IOException("Unable to prepare the backup.")
            staging.mkdirs()
            if (isGzip) {
                val tar = ProcessBuilder("tar", "-xzf", archive.path, "-C", staging.path)
                    .redirectErrorStream(true).start()
                val output = tar.inputStream.bufferedReader().readText()
                if (tar.waitFor() != 0) throw IOException("Could not unpack backup: ${output.takeLast(300)}")
            } else {
                ServerRepository.extractZip(archive, staging).getOrThrow()
            }
            moveBackupIntoServer(staging, serverDir, jarName, strict = isGzip)
        } finally {
            archive.delete()
            staging.deleteRecursively()
        }
    }
}
'''
open(m, 'w').write(s)

r = A + 'repository/BackupRepository.kt'
old = '''} else {
                        rawName.removePrefix("/")
                    }'''
assert open(r).read().count(old) == 1
sub(r, old, '''} else {
                        rawName.removePrefix("/").removePrefix("${serverDir.name}/")
                    }''')
