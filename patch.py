import subprocess, urllib.request

# The first set of changes, pinned to the commit that built successfully.
exec(urllib.request.urlopen('https://raw.githubusercontent.com/banpanel25/apex-server/93c3a4d6a2f1ac93da03db25bf824b1bc2f25808/patch.py').read().decode())

# All server software again (Paper, Purpur, Folia, Vanilla, Fabric, Forge, NeoForge...)
subprocess.run(['git', 'checkout', '--', w], check=True)

# RAM slider up to 20 GB on 64-bit phones
sub(A+'ui/components/ResourceAndRamComponents.kt',
    'return ((rawMax / 256) * 256).coerceAtLeast(768)',
    'val max = ((rawMax / 256) * 256).coerceAtLeast(768)\n    return if (is32BitArmDevice()) max else maxOf(max, 20480)')

# Colours
t = 'designsystem/src/commonMain/kotlin/com/devwithzachary/mineserve/designsystem/theme/MineServeColors.kt'
for name, value in dict(
        DarkSurface='090D16', DarkSurfaceContainerLow='101827', DarkSurfaceContainer='151F30',
        DarkOnSurface='F8FAFC', DarkPrimary='818CF8', DarkOnPrimary='0B1030',
        DarkPrimaryContainer='3730A3', DarkOnPrimaryContainer='E0E7FF', DarkTertiary='A78BFA',
        DarkOnTertiary='1E1040', DarkTertiaryContainer='5B21B6', DarkOnTertiaryContainer='EDE9FE',
        EmeraldSeed='22C55E', DarkWarning='F59E0B', DarkError='EF4444').items():
    s = open(t).read()
    s, n = re.subn(rf'(val {name} = Color\(0xFF)[0-9A-F]{{6}}', rf'\g<1>{value}', s)
    assert n == 1, name
    open(t, 'w').write(s)
# "Online" stays green, not the accent colour
sub(t, 'onlineEmeraldHighlight = MineServePalette.DarkPrimary', 'onlineEmeraldHighlight = MineServePalette.EmeraldSeed')
