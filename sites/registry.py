from sites.base import SiteReader
from sites.haaglanden import Haaglanden
from sites.rijnmond import Rijnmond

READERS: dict[str, SiteReader] = {reader.code: reader for reader in (Rijnmond(), Haaglanden())}
