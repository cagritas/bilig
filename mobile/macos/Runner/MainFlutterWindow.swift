import Cocoa
import FlutterMacOS
import Security

class MainFlutterWindow: NSWindow {
  private let serviceName = "run.cagri.bilig.vault"

  override func awakeFromNib() {
    let flutterViewController = FlutterViewController()
    var windowFrame = self.frame
    windowFrame.size = NSSize(width: 1120, height: 760)
    self.contentViewController = flutterViewController
    self.setFrame(windowFrame, display: true)
    self.center()
    self.minSize = NSSize(width: 720, height: 520)
    self.backgroundColor = NSColor(calibratedRed: 0.035, green: 0.035, blue: 0.043, alpha: 1.0)
    self.title = "BILIG"

    RegisterGeneratedPlugins(registry: flutterViewController)

    let channel = FlutterMethodChannel(
      name: "run.cagri.bilig/keystore",
      binaryMessenger: flutterViewController.engine.binaryMessenger
    )
    channel.setMethodCallHandler { [weak self] call, result in
      guard let self = self else { result(nil); return }
      let args = call.arguments as? [String: Any]
      switch call.method {
      case "write":
        guard let key = args?["key"] as? String, let val = args?["value"] as? String else {
          result(FlutterError(code: "BAD_ARGS", message: "Missing key/value", details: nil))
          return
        }
        result(self.writeKeychain(key: key, value: val))
      case "read":
        guard let key = args?["key"] as? String else {
          result(FlutterError(code: "BAD_ARGS", message: "Missing key", details: nil))
          return
        }
        result(self.readKeychain(key: key))
      case "delete":
        guard let key = args?["key"] as? String else {
          result(FlutterError(code: "BAD_ARGS", message: "Missing key", details: nil))
          return
        }
        self.deleteKeychain(key: key)
        result(true)
      case "getPendingDeepLink":
        let link = AppDelegate.pendingDeepLink
        AppDelegate.pendingDeepLink = nil
        result(link)
      default:
        result(FlutterMethodNotImplemented)
      }
    }

    super.awakeFromNib()
  }

  private func writeKeychain(key: String, value: String) -> Bool {
    guard let data = value.data(using: .utf8) else { return false }
    let query: [String: Any] = [
      kSecClass as String: kSecClassGenericPassword,
      kSecAttrService as String: serviceName,
      kSecAttrAccount as String: key,
    ]
    SecItemDelete(query as CFDictionary)
    var attrs = query
    attrs[kSecValueData as String] = data
    let status = SecItemAdd(attrs as CFDictionary, nil)
    if status == errSecSuccess {
      return true
    }
    UserDefaults.standard.set(value, forKey: "bilig.kv.\(key)")
    return true
  }

  private func readKeychain(key: String) -> String? {
    let query: [String: Any] = [
      kSecClass as String: kSecClassGenericPassword,
      kSecAttrService as String: serviceName,
      kSecAttrAccount as String: key,
      kSecReturnData as String: true,
      kSecMatchLimit as String: kSecMatchLimitOne,
    ]
    var item: CFTypeRef?
    let status = SecItemCopyMatching(query as CFDictionary, &item)
    if status == errSecSuccess, let data = item as? Data, let str = String(data: data, encoding: .utf8) {
      return str
    }
    return UserDefaults.standard.string(forKey: "bilig.kv.\(key)")
  }

  private func deleteKeychain(key: String) {
    let query: [String: Any] = [
      kSecClass as String: kSecClassGenericPassword,
      kSecAttrService as String: serviceName,
      kSecAttrAccount as String: key,
    ]
    SecItemDelete(query as CFDictionary)
    UserDefaults.standard.removeObject(forKey: "bilig.kv.\(key)")
  }
}
