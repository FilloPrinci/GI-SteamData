"""Compila PyLucene nell'ambiente virtuale attivo.

PyLucene è il codice Java di Lucene reso importabile da Python con JCC. Qui si
scaricano i JAR ufficiali e JCC genera il modulo `lucene` solo per le classi che
servono al progetto: è più rapido che compilare l'intera distribuzione.
"""

import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

LUCENE_VERSION = "10.5.0"
MIN_JAVA = 21
MODULES = ("lucene-core", "lucene-analysis-common", "lucene-queryparser")
MAVEN = "https://repo1.maven.org/maven2/org/apache/lucene"
BUILD_DIR = Path(__file__).resolve().parent.parent / "data" / "build" / "pylucene"

LUCENE_CLASSES = """
analysis.Analyzer analysis.CharArraySet analysis.StopwordAnalyzerBase analysis.TokenStream
analysis.core.KeywordAnalyzer analysis.en.EnglishAnalyzer analysis.standard.StandardAnalyzer
analysis.miscellaneous.PerFieldAnalyzerWrapper analysis.tokenattributes.CharTermAttribute
document.Document document.Field document.Field$Store document.StoredField
document.StringField document.TextField
index.DirectoryReader index.IndexReader index.IndexWriter index.IndexWriterConfig
index.IndexWriterConfig$OpenMode index.IndexableField index.StoredFields index.Term
queryparser.classic.MultiFieldQueryParser queryparser.classic.ParseException
queryparser.classic.QueryParser queryparser.classic.QueryParser$Operator
queryparser.classic.QueryParserBase
search.BooleanClause search.BooleanClause$Occur search.BooleanQuery search.BooleanQuery$Builder
search.BoostQuery search.Explanation search.IndexSearcher search.Query search.ScoreDoc
search.TermQuery search.TopDocs search.TotalHits
search.similarities.BM25Similarity search.similarities.ClassicSimilarity
search.similarities.Similarity search.similarities.TFIDFSimilarity
store.ByteBuffersDirectory store.Directory store.FSDirectory
util.Version
""".split()
JAVA_CLASSES = """
java.io.Reader java.io.StringReader java.lang.Float java.lang.System
java.nio.file.Path java.nio.file.Paths java.util.Arrays java.util.HashMap java.util.Map
java.util.function.DoubleConsumer java.util.function.IntConsumer
java.util.function.LongConsumer
""".split()
JAVA_PACKAGES = ("java.io", "java.lang", "java.nio.file", "java.util")


def find_jdk() -> Path:
    """Trova il JDK e controlla che la versione sia sufficiente."""
    javac = shutil.which("javac")
    if not javac:
        raise SystemExit("Manca il JDK: installa il pacchetto java-devel")
    output = subprocess.run([javac, "-version"], capture_output=True, text=True)
    version = int(re.search(r"javac (\d+)", output.stdout + output.stderr)[1])
    if version < MIN_JAVA:
        raise SystemExit(f"Serve Java {MIN_JAVA} o successivo, trovato {version}")
    return Path(javac).resolve().parent.parent


def get_jars() -> list[Path]:
    """Scarica i JAR di Lucene, oppure usa quelli in LUCENE_JAR_DIR."""
    if local := os.environ.get("LUCENE_JAR_DIR"):
        return sorted(Path(local).resolve().glob("*.jar"))
    jars = []
    for module in MODULES:
        name = f"{module}-{LUCENE_VERSION}.jar"
        target = BUILD_DIR / name
        if not target.exists():
            print(f"Scarico {name}")
            partial = target.with_suffix(".part")
            urllib.request.urlretrieve(f"{MAVEN}/{module}/{LUCENE_VERSION}/{name}", partial)
            partial.rename(target)
        jars.append(target)
    return jars


def run(command: list[str], env: dict[str, str]) -> None:
    """Esegue un comando e mostra l'output solo se fallisce."""
    result = subprocess.run(command, env=env, cwd=BUILD_DIR, capture_output=True, text=True)
    if result.returncode:
        print((result.stdout + result.stderr)[-3000:])
        raise SystemExit(f"Comando fallito: {' '.join(command[:4])} ...")


def main() -> None:
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Attiva prima l'ambiente virtuale")
    jdk = find_jdk()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    jars = get_jars()
    # JCC cerca le librerie Java in cartelle che i JDK recenti non hanno più.
    lib, server = jdk / "lib", jdk / "lib" / "server"
    flags = [f"-L{lib}", "-ljava", f"-L{server}", "-ljvm",
             f"-Wl,-rpath={lib}", f"-Wl,-rpath={server}"]
    env = os.environ | {"JAVA_HOME": str(jdk), "JCC_JDK": str(jdk), "NO_SHARED": "1",
                        "JCC_LFLAGS": os.pathsep.join(flags)}

    print("Compilo JCC")
    run([sys.executable, "-m", "pip", "install", "--no-build-isolation", "jcc"], env)
    print("Compilo il modulo lucene (può richiedere qualche minuto)")
    command = [sys.executable, "-m", "jcc"]
    for jar in jars:
        command += ["--include", str(jar), "--classpath", str(jar)]
    for package in JAVA_PACKAGES:
        command += ["--package", package]
    command += JAVA_CLASSES + [f"org.apache.lucene.{name}" for name in LUCENE_CLASSES]
    command += ["--python", "lucene", "--version", LUCENE_VERSION, "--use_full_names",
                "--reserved", "DEFAULT_TYPE", "--files", "8", "--build", "--install"]
    run(command, env)
    print("PyLucene installato")


if __name__ == "__main__":
    main()
