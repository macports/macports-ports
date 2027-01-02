#!/bin/bash
# Build the viewer from the tagged Swift sources, without the upstream
# release pipeline's keychain lookup, network fetch, or local installation.
set -euo pipefail
version=$1
work="$PWD/out"
app="$work/TailRove.app"
contents="$app/Contents"
fw="$PWD/../WebRTC.xcframework/macos-x86_64_arm64"
mkdir -p "$contents"/{MacOS,Resources,Frameworks} "$work/AppIcon.iconset"
source scripts/core.sh
compile_core -Osize
common=(-swift-version 6 -target arm64-apple-macosx14.0 -module-cache-path "$work/modules" -D PUBLIC_RELEASE)
swiftc "${common[@]}" Sources/Artwork.swift scripts/Icon.swift -o "$work/icon"
"$work/icon" "$work/AppIcon.iconset"
iconutil -c icns "$work/AppIcon.iconset" -o "$contents/Resources/AppIcon.icns"
swiftc "${common[@]}" -Osize -whole-module-optimization -Xlinker -dead_strip \
    -F "$fw" -framework WebRTC "${core_module[@]}" \
    -Xlinker -rpath -Xlinker '@executable_path/../Frameworks' \
    Sources/*.swift -o "$contents/MacOS/TailRove"

plist="$contents/Info.plist"
cp Info.plist "$plist"
plutil -replace CFBundleIdentifier -string org.macports.TailRove "$plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace CFBundleVersion -string "$version" "$plist"
plutil -insert ViewerBuildTime -integer 1 "$plist"
cp ../WebRTC.xcframework/LICENSE "$contents/Resources/WebRTC-LICENSE.txt"
bash scripts/install-notices.sh "$contents/Resources"

# Embed just the arm64 runtime and its resources. No developer keys required.
framework="$contents/Frameworks/WebRTC.framework"
mkdir -p "$framework/Versions/A"
ditto "$fw/WebRTC.framework/Versions/A/Resources" "$framework/Versions/A/Resources"
lipo "$fw/WebRTC.framework/Versions/A/WebRTC" -thin arm64 -output "$framework/Versions/A/WebRTC"
ln -s A "$framework/Versions/Current"
ln -s Versions/Current/WebRTC "$framework/WebRTC"
ln -s Versions/Current/Resources "$framework/Resources"
strip -x "$contents/MacOS/TailRove" "$framework/Versions/A/WebRTC"
codesign --force --sign - "$framework"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
