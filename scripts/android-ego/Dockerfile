FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 \
    ANDROID_SDK_ROOT=/opt/android-sdk \
    ANDROID_HOME=/opt/android-sdk \
    ANDROID_NDK_HOME=/opt/android-sdk/ndk/28.2.13676358 \
    ANDROID_NDK_ROOT=/opt/android-sdk/ndk/28.2.13676358 \
    VCPKG_ROOT=/opt/vcpkg \
    CARGO_HOME=/opt/cargo \
    RUSTUP_HOME=/opt/rustup \
    PUB_CACHE=/opt/pub-cache \
    FLUTTER_SUPPRESS_ANALYTICS=true \
    CI=true
ENV PATH="/opt/flutter/bin:/opt/cargo/bin:/opt/android-sdk/cmdline-tools/latest/bin:/usr/lib/jvm/java-17-openjdk-amd64/bin:${PATH}"
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git unzip zip python3 build-essential autoconf automake \
    libtool clang cmake gcc-multilib g++-multilib libclang-dev llvm-dev nasm \
    ninja-build pkg-config libssl-dev openjdk-17-jdk-headless libayatana-appindicator3-dev \
    libasound2-dev libc6-dev libunwind-dev libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev libgtk-3-dev libpulse-dev libva-dev \
    libxcb-randr0-dev libxcb-shape0-dev libxcb-xfixes0-dev libxdo-dev libxfixes-dev

RUN curl --fail --location --proto '=https' --tlsv1.2 https://sh.rustup.rs -o /tmp/rustup.sh \
    && sh /tmp/rustup.sh -y --profile minimal --default-toolchain 1.75.0 \
    && rustup target add aarch64-linux-android \
    && cargo install cargo-ndk --version 3.1.2 --locked

RUN git clone --depth 1 --branch 3.24.5 https://github.com/flutter/flutter.git /opt/flutter \
    && flutter config --no-analytics \
    && flutter precache --android

RUN mkdir -p /opt/android-sdk/cmdline-tools /tmp/android-cli \
    && curl --fail --location --proto '=https' --tlsv1.2 \
       https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip -o /tmp/android-cli.zip \
    && unzip -q /tmp/android-cli.zip -d /tmp/android-cli \
    && mv /tmp/android-cli/cmdline-tools /opt/android-sdk/cmdline-tools/latest \
    && sdkmanager --licenses < <(yes) \
    && sdkmanager 'platforms;android-36' 'build-tools;36.0.0' 'ndk;28.2.13676358' 'platform-tools'

RUN git clone https://github.com/microsoft/vcpkg.git /opt/vcpkg \
    && git -C /opt/vcpkg checkout 9e593bb18ea69cc5095e012465dcd675a822ed0d \
    && /opt/vcpkg/bootstrap-vcpkg.sh -disableMetrics

WORKDIR /work
CMD ["python3", "build_android_ego.py"]
