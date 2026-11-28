import AppKit

extension ReplicaPanel {
    func prepareCardContextMenu(for event: NSEvent) {
        guard event.window === self,
              event.type == .rightMouseDown || (event.type == .leftMouseDown && event.modifierFlags.contains(.control)),
              let collection = collectionFocusTarget as? ReplicaNativeCollectionHost,
              collection.window === self else { return }
        collection.prepareContextSelection(at: event.locationInWindow)
    }
}
