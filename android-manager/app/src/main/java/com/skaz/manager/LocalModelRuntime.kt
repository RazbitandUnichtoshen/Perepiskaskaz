package com.skaz.manager

import android.os.Build
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Contents
import com.google.ai.edge.litertlm.ConversationConfig
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import com.google.ai.edge.litertlm.ThinkingConfig
import java.io.File
import java.io.FileInputStream
import java.security.MessageDigest

/**
 * Optional on-device LLM. Failure never prevents Telegram or the rule-based core from running.
 */
object LocalModelRuntime {
    private const val EXPECTED_SHA256 = "03e7da1eb1108b50dffaa9bb52cc7bcbad2eb0c66ca990267f480c1e545d2856"
    private var engine: Engine? = null
    private var activeBackend: String = "none"

    @JvmStatic
    @Synchronized
    fun initialize(modelPath: String): String {
        if (engine != null) return activeBackend
        require(Build.VERSION.SDK_INT >= 30) { "Local model requires Android 11 or newer" }
        require(Build.SUPPORTED_ABIS.any { it == "arm64-v8a" || it == "x86_64" }) {
            "Local model requires a supported 64-bit CPU"
        }
        val model = File(modelPath)
        if (!model.isFile || model.length() != 344671744L || sha256(model) != EXPECTED_SHA256) {
            model.delete()
            throw IllegalArgumentException("Local model is missing, incomplete, or failed integrity verification")
        }

        // Try GPU first; LiteRT-LM CPU remains the compatibility fallback.
        try {
            engine = createEngine(model.absolutePath, true)
            activeBackend = "GPU"
            return activeBackend
        } catch (error: OutOfMemoryError) {
            closeEngine()
            throw error
        } catch (_: Throwable) {
            closeEngine()
        }
        engine = createEngine(model.absolutePath, false)
        activeBackend = "CPU"
        return activeBackend
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).buffered().use { input ->
            val buffer = ByteArray(1024 * 1024)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    private fun createEngine(path: String, useGpu: Boolean): Engine {
        val runtime = Engine(
            EngineConfig(
                modelPath = path,
                backend = if (useGpu) Backend.GPU() else Backend.CPU(),
            )
        )
        runtime.initialize()
        return runtime
    }

    @JvmStatic
    @Synchronized
    fun generate(systemPrompt: String, userPrompt: String): String {
        val active = engine ?: return ""
        val config = ConversationConfig(
            systemInstruction = Contents.of(systemPrompt),
            thinkingConfig = ThinkingConfig(enableThinking = false, thinkingTokenBudget = 0),
            maxOutputToken = 512,
        )
        try {
            active.createConversation(config).use { conversation ->
                return conversation.sendMessage(userPrompt).text.orEmpty().trim()
            }
        } catch (error: Throwable) {
            closeEngine()
            activeBackend = "failed"
            throw error
        }
    }

    @JvmStatic
    @Synchronized
    fun shutdown() {
        closeEngine()
        activeBackend = "none"
    }

    private fun closeEngine() {
        try {
            engine?.close()
        } catch (_: Throwable) {
            // A failed native cleanup must not prevent the bot's fallback mode.
        }
        engine = null
    }
}
