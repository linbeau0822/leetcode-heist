# Heist City: a GTA-style game for practicing coding problems.
# One image with every language toolchain the grader supports.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 nodejs openjdk-21-jdk-headless g++ golang-go rustc \
        ca-certificates curl unzip \
    && rm -rf /var/lib/apt/lists/*

# Kotlin compiler (not packaged by Ubuntu). Bump the version with --build-arg KOTLIN_VERSION=...
ARG KOTLIN_VERSION=2.1.0
RUN curl -fsSL -o /tmp/kotlin.zip \
        "https://github.com/JetBrains/kotlin/releases/download/v${KOTLIN_VERSION}/kotlin-compiler-${KOTLIN_VERSION}.zip" \
    && unzip -q /tmp/kotlin.zip -d /opt \
    && rm /tmp/kotlin.zip \
    && ln -s /opt/kotlinc/bin/kotlinc /usr/local/bin/kotlinc

# Precompiled <bits/stdc++.h> so C++ submissions compile about twice as fast.
RUN mkdir -p /opt/pch/bits \
    && H=$(echo '#include <bits/stdc++.h>' | g++ -std=c++17 -x c++ -E -H - 2>&1 >/dev/null | grep -m1 'stdc++.h' | awk '{print $2}') \
    && cp "$H" /opt/pch/bits/stdc++.h \
    && g++ -std=c++17 -O2 -pipe -x c++-header /opt/pch/bits/stdc++.h -o /opt/pch/bits/stdc++.h.gch

# Code runs as an unprivileged user inside the container.
RUN useradd -m -u 10001 heist && mkdir -p /data /app && chown heist:heist /data
WORKDIR /app
COPY --chown=heist:heist . /app

USER heist
ENV HOME=/home/heist \
    HEIST_DB=/data/heist.db \
    HEIST_CACHE=/tmp/heist-cache \
    PORT=8080

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/meta', timeout=4)" || exit 1

CMD ["python3", "server/app.py"]
