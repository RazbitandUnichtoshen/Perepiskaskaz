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
import java.util.concurrent.Callable
import java.util.concurrent.Executors

/**
 * Optional on-device LLM. Failure never prevents Telegram or the rule-based core from running.
 */
object LocalModelRuntime {
    private const val EXPECTED_SHA256 = "03e7da1eb1108b50dffaa9bb52cc7bcbad2eb0c66ca990267f480c1e545d2856"
    private val engineExecutor = Executors.newSingleThreadExecutor { task ->
        Thread(task, "skaz-local-llm").apply { isDaemon = true }
    }
    private var engine: Engine? = null
    private var activeBackend: String = "none"

    @JvmStatic
    fun initialize(modelPath: String): String = onEngineThread {
        synchronized(this) {
            if (engine != null) return@synchronized activeBackend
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
                return@synchronized activeBackend
            } catch (error: OutOfMemoryError) {
                closeEngine()
                throw error
            } catch (_: Throwable) {
                closeEngine()
            }
            engine = createEngine(model.absolutePath, false)
            activeBackend = "CPU"
            activeBackend
        }
    }

    private fun <T> onEngineThread(action: () -> T): T {
        if (Thread.currentThread().name == "skaz-local-llm") return action()
        return engineExecutor.submit(Callable { action() }).get()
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
    fun generate(systemPrompt: String, userPrompt: String): String = onEngineThread {
        synchronized(this) {
            val active = engine ?: return@synchronized ""
            val config = ConversationConfig(
                systemInstruction = Contents.of(systemPrompt),
                thinkingConfig = ThinkingConfig(enableThinking = false, thinkingTokenBudget = 0),
                maxOutputToken = 512,
            )
            try {
                active.createConversation(config).use { conversation ->
                    conversation.sendMessage(userPrompt).text.orEmpty().trim()
                }
            } catch (error: Throwable) {
                closeEngine()
                activeBackend = "failed"
                throw error
            }
        }
    }

    @JvmStatic
    fun shutdown() {
        try {
            onEngineThread {
                synchronized(this) {
                    closeEngine()
                    activeBackend = "none"
                }
            }
        } finally {
            engineExecutor.shutdown()
        }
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
