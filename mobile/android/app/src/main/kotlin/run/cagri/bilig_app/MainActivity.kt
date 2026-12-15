package run.cagri.bilig_app

import android.content.Context
import android.content.Intent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val channelName = "run.cagri.bilig/keystore"
    private var pendingDeepLink: String? = null

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        val data = intent.dataString
        if (!data.isNullOrBlank()) {
            pendingDeepLink = data
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val initialData = intent?.dataString
        if (!initialData.isNullOrBlank()) {
            pendingDeepLink = initialData
        }

        val prefs = getSharedPreferences("run.cagri.bilig.vault", Context.MODE_PRIVATE)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channelName).setMethodCallHandler { call, result ->
            when (call.method) {
                "write" -> {
                    val key = call.argument<String>("key")
                    val value = call.argument<String>("value")
                    if (key == null || value == null) {
                        result.error("BAD_ARGS", "Missing key/value", null)
                    } else {
                        prefs.edit().putString(key, value).apply()
                        result.success(true)
                    }
                }
                "read" -> {
                    val key = call.argument<String>("key")
                    if (key == null) {
                        result.error("BAD_ARGS", "Missing key", null)
                    } else {
                        result.success(prefs.getString(key, null))
                    }
                }
                "delete" -> {
                    val key = call.argument<String>("key")
                    if (key == null) {
                        result.error("BAD_ARGS", "Missing key", null)
                    } else {
                        prefs.edit().remove(key).apply()
                        result.success(true)
                    }
                }
                "getPendingDeepLink" -> {
                    val link = pendingDeepLink
                    pendingDeepLink = null
                    result.success(link)
                }
                else -> result.notImplemented()
            }
        }
    }
}
