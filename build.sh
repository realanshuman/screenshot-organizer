#!/bin/zsh
# Builds "Screenshot Organizer.app" into ./build. Needs Apple's Command Line Tools.
set -e
cd "${0:A:h}"
app="build/Screenshot Organizer.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
swiftc -O -target "$(uname -m)-apple-macos13.0" -swift-version 5 main.swift -o "$app/Contents/MacOS/Screenshot Organizer"
cp organize_screenshots.py "$app/Contents/Resources/"
why="To sort your screenshots into day folders."
cat > "$app/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Screenshot Organizer</string>
<key>CFBundleIdentifier</key><string>local.screenshot-organizer</string>
<key>CFBundleName</key><string>Screenshot Organizer</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>LSUIElement</key><true/>
<key>NSDesktopFolderUsageDescription</key><string>$why</string>
<key>NSDocumentsFolderUsageDescription</key><string>$why</string>
<key>NSDownloadsFolderUsageDescription</key><string>$why</string>
</dict></plist>
P
codesign --force --sign - "$app"
echo "Built $app"
