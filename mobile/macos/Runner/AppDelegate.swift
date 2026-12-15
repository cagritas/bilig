import Cocoa
import FlutterMacOS

@main
class AppDelegate: FlutterAppDelegate {
  static var pendingDeepLink: String?

  override func application(_ application: NSApplication, open urls: [URL]) {
    if let first = urls.first {
      AppDelegate.pendingDeepLink = first.absoluteString
    }
  }

  override func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
    return true
  }

  override func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool {
    return true
  }
}
