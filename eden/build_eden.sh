#!/bin/bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
export ANDROID_SDK_ROOT=$HOME/Library/Android/sdk ANDROID_HOME=$HOME/Library/Android/sdk
export ANDROID_NDK_ROOT=$ANDROID_SDK_ROOT/ndk/28.2.13676358
export CMAKE_BUILD_PARALLEL_LEVEL=8 PATH=/opt/homebrew/bin:$PATH
cd $HOME/Developer/eden-rp4/src/android
./gradlew --no-daemon assembleMainlineRelease -PYUZU_ANDROID_ARGS="-DUSE_CCACHE=false" "$@"
