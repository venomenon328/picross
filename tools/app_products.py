"""Fixed program identities. Never configured by checkout or update requests."""
from dataclasses import dataclass
from pathlib import Path


SOURCE_REPOSITORY = 'venomenon328/picross'
SOURCE_REPOSITORY_ID = 1381196633
MIB = 1024 * 1024


@dataclass(frozen=True)
class Distribution:
    repository: str
    repository_id: int
    anchor: str

    def binding(self):
        return {'repository': self.repository, 'repository_id': self.repository_id, 'anchor': self.anchor}


@dataclass(frozen=True)
class Product:
    key: str
    title: str
    executable: str
    install_directory: str
    state_directory: str
    anchor: str
    directory: str
    msi_title: str
    icon_resource: str
    distribution: Distribution | None = None

    @property
    def package(self): return 'tools/' + self.directory
    @property
    def source(self): return Path(__file__).resolve().parents[1] / self.package
    @property
    def registry(self): return 'Software\\' + self.state_directory
    @property
    def marker(self): return 'Global\\' + self.state_directory + '.Running.'
    @property
    def environment(self): return self.key + '-app-release'
    @property
    def prefix(self): return self.key + '-v'
    @property
    def provenance(self): return 'picross-' + self.key + '-release-v1'
    @property
    def signed(self): return 'picross-' + self.key + '-release-v2'
    @property
    def distribution_provenance(self): return 'picross-' + self.key + '-release-v3'
    @property
    def distribution_signed(self): return 'picross-' + self.key + '-release-v4'
    @property
    def signature(self): return 'picross-' + self.key + '-signature-v1'
    @property
    def trust(self): return 'picross-' + self.key + '-trust-v1'
    @property
    def line(self): return tuple(map(int, self.anchor.split('.')[:2]))

    @property
    def build_line(self):
        return (0, 6) if self.key == 'pg' else (0, 7)

    # Update resource policy, shared by the client and the PG publisher.
    # packaging/UpdateHelper.cs holds the matching compiled limit.
    @property
    def update_bytes(self):
        """Inclusive total of the five signed payload assets."""
        return (2048 if self.key == 'pg' else 512) * MIB

    @property
    def sidecar_bytes(self):
        return 8 * MIB

    @property
    def download_seconds(self):
        return 1800 if self.key == 'pg' else 300

    @property
    def handshake_seconds(self):
        """The helper hashes every staged byte before it answers READY."""
        return 300 if self.key == 'pg' else 20

    @property
    def first_patch(self):
        return {'pe': 69, 'pw': 95, 'pg': 131}[self.key]

    def build_version(self, offset=0):
        major, minor = self.build_line
        return f'{major}.{minor}.{self.first_patch + offset}'

    def supports_line(self, version):
        if self.key == 'pg' and version[:2] == self.line:
            return version[2] <= self.first_patch
        return version[:2] == self.line or (
            version[:2] == self.build_line and version[2] >= self.first_patch)


PW = Product('pw', 'Picross-Produktionsassistent', 'Picross-Start', 'Picross-Produktionsassistent', 'PicrossProductionWorkspace', '0.1.0',
             'production_workspace', 'Picross-Produktionsassistent', 'assets/launcher.ico',
             Distribution('venomenon328/picross-pw', 1482489022, '20d14e217ac8b95c26eacb3610ca66ddabe0b948'))
PE = Product('pe', 'Picross-Bestandseditor', 'Picross-Bestandseditor', 'PicrossPuzzleEditor', 'PicrossPuzzleEditor', '0.2.0',
             'puzzle_editor', 'Picross-Bestandseditor', 'assets/editor.ico',
             Distribution('venomenon328/picross-pe', 1482489689, '734afb36050f4893f4dcb70aea8feedb5f86a3d6'))
PG = Product('pg', 'Picross', 'Picross-Game', 'PicrossGame', 'PicrossGame', '0.1.0',
             'game_app', 'Picross-Spiel', 'assets/game.ico')
PRODUCTS = (PW, PE, PG)

# PG keeps the patch counter across the manual MSI transition.
PG_RESERVED_PATCHES = frozenset((126, 127, 129))
PG_LAST = '0.1.131'
PG_SOURCE = 'd54b194d81f8ccea7991030dff5344938cc1aef3'
PG_PIN = (487983298, '89a23ff66a139b65c2a682c3636634e6b358a79cf6985dc0b5fa14577f28b872',
          '54db7fd7a1c2b548ff60a5e95f8a8900173cbee654486eb0595df8b342eaa606')


def check_pg_predecessor(row):
    assets = row['assets']
    hashes = {a['name']: a['digest'] for a in assets if a['state'] == 'uploaded'}
    if not (row['id'] == PG_PIN[0] and row['target_commitish'] == PG_SOURCE and
            row['tag_name'] == PG.prefix + PG_LAST and row['draft'] is False and
            row['prerelease'] is False and row['published_at'] and
            len(hashes) == len(assets) == 7 and
            hashes.get('manifest.json') == 'sha256:' + PG_PIN[1] and
            hashes.get('manifest.sig.json') == 'sha256:' + PG_PIN[2]):
        raise ValueError('Changed final PG 0.1 release')
