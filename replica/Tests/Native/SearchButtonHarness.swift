import AppKit
import PastoCore

@main
struct SearchButtonHarness {
    struct Failure: Error, CustomStringConvertible { let description: String }

    static func require(_ condition: @autoclosure () -> Bool, line: UInt = #line) throws {
        if !condition() { throw Failure(description: "Search assertion failed at line \(line)") }
    }

    @MainActor static func main() {
        _ = NSApplication.shared
        NSApp.setActivationPolicy(.accessory)
        Task { @MainActor in
            do { try await run(); exit(0) }
            catch { print("Search regression failed: \(error)"); exit(1) }
        }
        NSApp.run()
    }

    @MainActor static func run() async throws {
        _ = NSApplication.shared
        guard let screen = NSScreen.main else { throw Failure(description: "No window-server screen") }
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let board = NSPasteboard(name: .init("PastoSearchHarness-\(UUID().uuidString)"))
        defer { board.releaseGlobally() }
        let store = try ClipboardStore(directoryURL: directory)
        let matchingID = try store.add(ClipboardItem(plainText: "FIRST search fixture",
            payloads: [NSPasteboard.PasteboardType.string.rawValue: Data("FIRST search fixture".utf8)]))
        _ = try store.add(ClipboardItem(plainText: "SECOND search fixture",
            payloads: [NSPasteboard.PasteboardType.string.rawValue: Data("SECOND search fixture".utf8)]))
        let ui = ReplicaUIController(store: store)
        ui.pasteboard = board
        let panel = ui.panel
        defer { panel.orderOut(nil) }
        panel.setFrameOrigin(.init(x: screen.frame.maxX + 200, y: screen.frame.maxY + 200))
        ui.showPanel()
        panel.setFrameOrigin(.init(x: screen.frame.maxX + 200, y: screen.frame.maxY + 200))
        try await Task.sleep(for: .milliseconds(500))
        let content = panel.contentView!

        func descendants<T: NSView>(in view: NSView, of type: T.Type) -> [T] {
            (view as? T).map { [$0] } ?? view.subviews.flatMap { descendants(in: $0, of: type) }
        }
        guard let button = descendants(in: content, of: NSButton.self).first(where: {
            $0.accessibilityLabel() == "搜索剪贴板"
        }), let field = descendants(in: content, of: ReplicaSearchEditor.SearchField.self).first else {
            throw Failure(description: "Missing native search controls")
        }
        let editor = field.f_100045c2c().f_100041f9c()
        func key(_ code: UInt16, _ chars: String, _ modifiers: NSEvent.ModifierFlags = []) {
            panel.sendEvent(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: modifiers,
                timestamp: 0, windowNumber: panel.windowNumber, context: nil, characters: chars,
                charactersIgnoringModifiers: chars, isARepeat: false, keyCode: code)!)
        }

        let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 8, pixelsHigh: 8,
            bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        let png = bitmap.representation(using: .png, properties: [:])!
        let imageID = try store.add(ClipboardItem(kind: .image, payloads: ["public.png": png]))
        _ = try store.add(ClipboardItem(kind: .files, payloads: [
            "public.file-url": Data(directory.appendingPathComponent("picture.png").absoluteString.utf8)
        ]))
        let group = try store.createPinboard(name: "Text only")
        try store.assign(ids: [matchingID], to: group.id)
        ui.state.toolbarOwner?.applySearchQuery([.filter(1, "Image")])
        try await Task.sleep(for: .milliseconds(500))
        try require(ui.state.visibleItems.map(\.id) == [imageID])
        try require(ui.state.collectionOwner?.appliedItems(for: ui.state)?.map(\.id) == [imageID])
        var previewedID: UUID?
        ui.state.collectionOwner?.previewItem(id: imageID) { input, _ in previewedID = input.id }
        try require(previewedID == imageID)
        ui.state.chooseList(identifier: group.id.uuidString)
        try await Task.sleep(for: .milliseconds(300))
        try require(ui.state.isSearchQueryEmpty && ui.state.pinboardID == group.id)
        try require(ui.state.visibleItems.map(\.id) == [matchingID])
        try require(ui.state.selectedItems.map(\.id) == [matchingID])
        previewedID = nil
        ui.state.collectionOwner?.previewItem(id: imageID) { input, _ in previewedID = input.id }
        try require(previewedID == nil)
        ui.state.collectionOwner?.previewItem(id: matchingID) { input, _ in previewedID = input.id }
        try require(previewedID == matchingID)
        ui.state.chooseList(identifier: ClipboardStore.historyListIdentifier)
        try await Task.sleep(for: .milliseconds(300))

        guard let host = ui.state.collectionOwner,
              let target = store.items.first(where: { $0.id == imageID }),
              let anchor = host.previewAnchor(for: imageID) else {
            throw Failure(description: "Missing image selection fixture")
        }
        ui.state.select(target)
        let before = host.appliedItems(for: ui.state)?.firstIndex(where: { $0.id == imageID })
        let location = anchor.convert(NSPoint(x: anchor.bounds.midX, y: anchor.bounds.midY), to: nil)
        host.mouseDown(with: NSEvent.mouseEvent(with: .leftMouseDown, location: location,
            modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
            windowNumber: panel.windowNumber, context: nil, eventNumber: 2, clickCount: 1, pressure: 1)!)
        _ = try store.add(ClipboardItem(plainText: "New history entry",
            payloads: [NSPasteboard.PasteboardType.string.rawValue: Data("New history entry".utf8)]))
        try await Task.sleep(for: .milliseconds(650))
        let after = host.appliedItems(for: ui.state)?.firstIndex(where: { $0.id == imageID })
        try require(before != nil && after != nil && before != after)
        try require(ui.state.selection == [imageID])
        var delivered: [UUID] = []
        ui.pasteItemsHandler = { ids, _ in delivered = ids; return true }
        ui.pasteSelection(plainTextOnly: false)
        try require(delivered == [imageID])

        var activationMilliseconds: [Double] = []
        for _ in 0..<3 {
            try require(!ui.state.searchVisible && panel.isVisible)
            content.layoutSubtreeIfNeeded()
            // Test the center, icon, padding, and edges through the real panel hit tree.
            for x in [CGFloat(1), button.bounds.midX, button.bounds.maxX - 1] {
                for y in [CGFloat(1), button.bounds.midY, button.bounds.maxY - 1] {
                    let hit = content.hitTest(button.convert(.init(x: x, y: y), to: content.superview))
                    guard hit === button || hit?.isDescendant(of: button) == true else {
                        throw Failure(description: "Search button blocked by \(String(describing: hit)) at \(x),\(y)")
                    }
                }
            }
            let clickPoint = button.convert(.init(x: button.bounds.midX, y: button.bounds.midY), to: nil)
            func mouse(_ type: NSEvent.EventType) -> NSEvent {
                NSEvent.mouseEvent(with: type, location: clickPoint, modifierFlags: [],
                    timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: panel.windowNumber,
                    context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!
            }
            let mouseUp = mouse(.leftMouseUp)
            NSApp.postEvent(mouseUp, atStart: true)
            panel.sendEvent(mouse(.leftMouseDown))
            let elapsed = (ProcessInfo.processInfo.systemUptime - mouseUp.timestamp) * 1000
            guard ui.state.toolbarOwner?.searchBar.isActive == true, panel.firstResponder === editor else {
                throw Failure(description: "Search activation deferred after mouse action returned (\(elapsed) ms)")
            }
            activationMilliseconds.append(elapsed)
            try await Task.sleep(for: .milliseconds(300))
            try require(ui.state.searchVisible && panel.firstResponder === editor)
            let fieldHit = content.hitTest(field.convert(.init(x: 8, y: field.bounds.midY), to: content.superview))
            try require(fieldHit === field || fieldHit?.isDescendant(of: field) == true)
            editor.insertText("FIRST", replacementRange: editor.selectedRange())
            let deadline = Date().addingTimeInterval(10)
            while ui.state.visibleItems.map(\.id) != [matchingID], Date() < deadline {
                try await Task.sleep(for: .milliseconds(100))
            }
            guard ui.state.query == "FIRST", ui.state.visibleItems.map(\.id) == [matchingID] else {
                throw Failure(description: "Search input/result mismatch: query=\(ui.state.query), nodes=\(ui.state.searchQueryNodes), local=\(store.search(query: "FIRST").count), count=\(ui.state.visibleItems.count), failed=\(ui.state.searchFailed)")
            }
            ui.state.applySearchInput(nodes: [], text: "", filters: [])
            ui.state.searchVisible = false
            try await Task.sleep(for: .milliseconds(300))
            guard !ui.state.searchVisible, panel.isVisible, ui.state.isSearchQueryEmpty else {
                throw Failure(description: "Search reset mismatch: active=\(ui.state.searchVisible), panel=\(panel.isVisible), empty=\(ui.state.isSearchQueryEmpty)")
            }
            key(3, "f", .command)
            try await Task.sleep(for: .milliseconds(300))
            try require(ui.state.searchVisible && panel.firstResponder === editor)
            // The original action toggles an already-active empty search closed.
            _ = button.sendAction(button.action, to: button.target)
            try require(!ui.state.searchVisible && ui.state.toolbarOwner?.searchBar.isActive == false)
            try await Task.sleep(for: .milliseconds(300))
        }
        store.preferences.pasteToActiveApp = true
        ui.pasteTargetName = { "Fixture Editor" }
        try require(ui.pasteActionTitle == "粘贴到 Fixture Editor")
        store.preferences.pasteToActiveApp = false
        try require(ui.pasteActionTitle == "复制到剪贴板")
        ui.state.stackIDs = [matchingID, imageID, matchingID]
        ui.state.stackPlainText = true
        ui.showStack()
        var accept = false
        var receivedPlain = false
        ui.pasteItemsHandler = { ids, plain in delivered = ids; receivedPlain = plain; return accept }
        try require(!ui.pasteEntireStack())
        try require(ui.state.stackIDs == [matchingID, imageID, matchingID] && ui.isStackVisible)
        accept = true
        try require(ui.pasteEntireStack())
        try require(delivered == [matchingID, imageID, matchingID] && receivedPlain)
        try require(ui.state.stackIDs.isEmpty && !ui.isStackVisible)
        for number in 0..<22 {
            let text = "context fixture " + String(number)
            _ = try store.add(ClipboardItem(plainText: text,
                payloads: [NSPasteboard.PasteboardType.string.rawValue: Data(text.utf8)]))
        }
        ui.showPanel()
        try await Task.sleep(for: .milliseconds(650))
        guard let grid = ui.state.collectionOwner,
              let scroller = descendants(in: grid, of: NSScrollView.self).first,
              let document = scroller.documentView else { throw Failure(description: "Missing card scroller") }
        let clip = scroller.contentView
        clip.scroll(to: .init(x: document.bounds.width - clip.bounds.width, y: 0))
        scroller.reflectScrolledClipView(clip)
        try require(clip.bounds.minX > 0)
        guard let card = grid.previewAnchor(for: imageID, revealIfNeeded: false) else {
            throw Failure(description: "Missing scrolled card")
        }
        let point = card.convert(.init(x: card.bounds.midX, y: card.bounds.midY), to: nil)
        let offset = clip.bounds.minX
        try require(ui.state.selection != [imageID])
        let click = NSEvent.mouseEvent(with: .rightMouseDown, location: point, modifierFlags: [],
            timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: panel.windowNumber,
            context: nil, eventNumber: 3, clickCount: 1, pressure: 1)!
        @MainActor final class MenuCapture {
            var menu: NSMenu?
            var copyIndex: Int?
        }
        let captured = MenuCapture()
        let watcher = NotificationCenter.default.addObserver(forName: NSMenu.didBeginTrackingNotification,
            object: nil, queue: .main) { note in
            MainActor.assumeIsolated {
                guard let menu = note.object as? NSMenu else { return }
                captured.menu = menu
                captured.copyIndex = menu.items.firstIndex(where: { $0.title == "拷贝" })
                let dismiss = Timer(timeInterval: 0.05, repeats: false) { _ in
                    MainActor.assumeIsolated { menu.cancelTracking() }
                }
                RunLoop.main.add(dismiss, forMode: .eventTracking)
            }
        }
        NSApp.sendEvent(click)
        NotificationCenter.default.removeObserver(watcher)
        try require(captured.menu != nil && ui.state.selection == [imageID])
        try require(clip.bounds.minX == offset)
        guard let copyIndex = captured.copyIndex, let cardMenu = captured.menu else { throw Failure(description: "Missing card copy command") }
        cardMenu.performActionForItem(at: copyIndex)
        try require(board.data(forType: .png) == png)
        let report: [String: Any] = ["passed": true, "scrolled_context_menu_copy": true, "search_hit_checks": 27,
            "mouse_search_cycles": 3, "keyboard_search_cycles": 3,
            "synchronous_activation": true, "mouse_up_to_focus_ms": activationMilliseconds]
        print(String(data: try JSONSerialization.data(withJSONObject: report), encoding: .utf8)!)
    }
}
