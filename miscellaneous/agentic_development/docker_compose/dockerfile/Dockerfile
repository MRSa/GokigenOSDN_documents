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
    && rm -rf /var/lib/apt/lists/*

ARG UID=1000
ARG GID=1000
RUN if getent group "${GID}" >/dev/null; then \
      EXISTING_GROUP="$(getent group "${GID}" | cut -d: -f1)"; \
      useradd -m -u "${UID}" -g "${EXISTING_GROUP}" -s /bin/bash dev; \
    else \
      groupadd -g "${GID}" dev && useradd -m -u "${UID}" -g dev -s /bin/bash dev; \
    fi

USER dev
WORKDIR /home/dev

# ----- Flutter SDK
ENV FLUTTER_HOME=/home/dev/flutter
ENV ANDROID_HOME=/home/dev/android-sdk
ENV PATH="${FLUTTER_HOME}/bin:${ANDROID_HOME}/cmdline-tools/latest/bin:${ANDROID_HOME}/platform-tools:/home/dev/.opencode/bin:${PATH}"

RUN curl -fsSL https://opencode.ai/v2/install | bash
RUN git clone --depth 1 --branch stable https://github.com/flutter/flutter.git "${FLUTTER_HOME}"

WORKDIR /workspace
CMD ["bash"]

