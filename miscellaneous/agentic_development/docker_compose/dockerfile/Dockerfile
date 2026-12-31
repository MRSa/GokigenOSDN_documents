FROM debian:trixie-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    git \
    unzip \
    xz-utils \
    zip \
    libglu1-mesa \
    openjdk-21-jdk-headless \
    openssh-client \
    clang cmake ninja-build pkg-config libgtk-3-dev \
    && rm -rf /var/lib/apt/lists/*

ARG UID=1000
ARG GID=1000
RUN set -eux; \
    if getent group "${GID}" >/dev/null; then \
      GROUP_NAME="$(getent group "${GID}" | cut -d: -f1)"; \
    else \
      groupadd -g "${GID}" dev; \
      GROUP_NAME="dev"; \
    fi; \
    if id -u "${UID}" >/dev/null 2>&1; then \
      USER_NAME="$(id -nu "${UID}")"; \
      usermod -g "${GROUP_NAME}" -s /bin/bash "${USER_NAME}"; \
    else \
      useradd -m -u "${UID}" -g "${GROUP_NAME}" -s /bin/bash dev; \
    fi

ENV HOME=/home/dev
ENV WORKSPACE=/workspace
ENV FLUTTER_SEED=/opt/flutter-seed
ENV FLUTTER_HOME=/home/dev/flutter
ENV ANDROID_HOME=/home/dev/android-sdk
ENV GRADLE_USER_HOME=/home/dev/.gradle
ENV PUB_CACHE=/home/dev/.pub-cache
ENV PATH="${FLUTTER_HOME}/bin:${ANDROID_HOME}/cmdline-tools/latest/bin:${ANDROID_HOME}/platform-tools:/home/dev/.local/bin:/home/dev/.opencode/bin:${PATH}"

# ----- Flutter SDK seed & directories (root)
RUN mkdir -p ${FLUTTER_SEED} ${FLUTTER_HOME} ${ANDROID_HOME} ${GRADLE_USER_HOME} ${PUB_CACHE} ${WORKSPACE} \
    && git clone --depth 1 --branch stable https://github.com/flutter/flutter.git ${FLUTTER_SEED} \
    && chown -R "${UID}:${GID}" ${FLUTTER_SEED} ${HOME} ${WORKSPACE}

USER ${UID}:${GID}

WORKDIR ${HOME}

# ----- OpenCode (v2)
RUN curl -fsSL https://opencode.ai/v2/install | bash \
    && command -v opencode || (ls -la /home/dev/.opencode/bin /home/dev/.local/bin && exit 1)

COPY --chown=${UID}:${GID} --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh

WORKDIR ${WORKSPACE}
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096", "--cors", "http://localhost:4096", "--cors", "http://127.0.0.1:4096"]
