// Menu bar front end for organize_screenshots.py, which does all the file work.
import AppKit
import ServiceManagement

let state = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Library/Application Support/Screenshot Organizer")
let failureNote = state.appendingPathComponent("daily-problem.txt")
let sortedFolder = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Desktop/Screenshots")

func organizer(_ args: [String]) -> (ok: Bool, text: String) {
    guard let script = Bundle.main.path(forResource: "organize_screenshots", ofType: "py") else {
        return (false, "The app is incomplete. Build it again.")
    }
    let p = Process(), pipe = Pipe()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    p.arguments = [script] + args
    p.standardOutput = pipe
    p.standardError = pipe
    do { try p.run() } catch { return (false, error.localizedDescription) }
    let data = pipe.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    let text = String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
    return (p.terminationStatus == 0, text)
}

// The daily job starts the app with --daily: sort, note any problem, quit. No icon.
if CommandLine.arguments.contains("--daily") {
    let r = organizer(["run", "--finished-days"])
    print(r.text)
    if r.ok { try? FileManager.default.removeItem(at: failureNote) }
    else { try? r.text.write(to: failureNote, atomically: true, encoding: .utf8) }
    exit(r.ok ? 0 : 1)
}

struct Status: Decodable {
    var daily: Bool
    var lastCount: Int
    var lastTime: String
}

final class App: NSObject, NSApplicationDelegate, NSMenuDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    let menu = NSMenu()
    let info = NSMenuItem(title: "Ready", action: nil, keyEquivalent: "")
    let problem = NSMenuItem(title: "Last daily run failed…", action: #selector(showProblem), keyEquivalent: "")
    let organize = NSMenuItem(title: "Organize Now", action: #selector(organizeNow), keyEquivalent: "")
    let undo = NSMenuItem(title: "Undo Last Run…", action: #selector(undoLast), keyEquivalent: "")
    let open = NSMenuItem(title: "Open Screenshots Folder", action: #selector(openFolder), keyEquivalent: "")
    let daily = NSMenuItem(title: "Organize Daily", action: #selector(toggleDaily), keyEquivalent: "")
    let login = NSMenuItem(title: "Open at Login", action: #selector(toggleLogin), keyEquivalent: "")
    var status = Status(daily: false, lastCount: 0, lastTime: "")
    var busy = false

    func applicationDidFinishLaunching(_ n: Notification) {
        item.button?.image = NSImage(systemSymbolName: "photo.on.rectangle.angled",
                                     accessibilityDescription: "Screenshot Organizer")
        item.button?.imagePosition = .imageLeading
        menu.autoenablesItems = false
        menu.delegate = self
        info.isEnabled = false
        let quit = NSMenuItem(title: "Quit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        for i in [info, problem, .separator(), organize, undo, open, .separator(), daily, login, .separator(), quit] {
            if i !== quit { i.target = self }
            menu.addItem(i)
        }
        item.menu = menu
        redraw()
        refresh()
    }

    // Opening the app again while it is running shows its menu.
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool {
        item.button?.performClick(nil)
        return false
    }

    func menuWillOpen(_ m: NSMenu) { redraw(); refresh() }

    func redraw() {
        problem.isHidden = !FileManager.default.fileExists(atPath: failureNote.path)
        organize.isEnabled = !busy
        daily.isEnabled = !busy
        daily.state = status.daily ? .on : .off
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
        undo.isEnabled = !busy && status.lastCount > 0
        undo.title = status.lastCount > 0
            ? "Undo Last Run (\(status.lastCount) from \(status.lastTime))…" : "Undo Last Run"
    }

    func refresh() {
        DispatchQueue.global().async {
            let r = organizer(["status"])
            let s = try? JSONDecoder().decode(Status.self, from: Data(r.text.utf8))
            // .common modes so the menu updates even while it is open.
            RunLoop.main.perform(inModes: [.common]) {
                if let s { self.status = s; self.redraw() }
            }
        }
    }

    func perform(_ args: [String], doing: String, failed: String) {
        busy = true
        info.title = doing
        item.button?.title = " …"
        redraw()
        DispatchQueue.global().async {
            let r = organizer(args)
            DispatchQueue.main.async {
                self.busy = false
                self.info.title = r.ok ? r.text : failed
                self.item.button?.title = r.ok ? " ✓" : " !"
                DispatchQueue.main.asyncAfter(deadline: .now() + 4) {
                    if !self.busy { self.item.button?.title = "" }
                }
                self.redraw()
                self.refresh()
                if !r.ok { self.alert(failed, r.text) }
            }
        }
    }

    @discardableResult
    func alert(_ title: String, _ text: String, confirm: String? = nil) -> Bool {
        let a = NSAlert()
        a.messageText = title
        a.informativeText = text
        a.addButton(withTitle: confirm ?? "OK")
        if confirm != nil { a.addButton(withTitle: "Cancel") }
        NSApp.activate(ignoringOtherApps: true)
        return a.runModal() == .alertFirstButtonReturn
    }

    @objc func organizeNow() {
        perform(["run"], doing: "Organizing…", failed: "Some screenshots were not organized")
    }

    @objc func undoLast() {
        if alert("Put back \(status.lastCount) screenshots?",
                 "They will leave their day folders and return to where they were before the run on \(status.lastTime).",
                 confirm: "Put Back") {
            perform(["undo"], doing: "Putting back…", failed: "Some screenshots were not put back")
        }
    }

    @objc func openFolder() {
        if !NSWorkspace.shared.open(sortedFolder) {
            alert("No Screenshots folder yet", "It is created on your Desktop the first time you organize.")
        }
    }

    @objc func toggleDaily() {
        perform([status.daily ? "daily-off" : "daily-on"], doing: "Updating…",
                failed: "The daily run was not changed")
    }

    @objc func toggleLogin() {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() }
            else { try SMAppService.mainApp.register() }
        } catch { alert("Open at Login was not changed", error.localizedDescription) }
        redraw()
    }

    @objc func showProblem() {
        alert("The last daily run failed", (try? String(contentsOf: failureNote, encoding: .utf8)) ?? "")
    }
}

let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
