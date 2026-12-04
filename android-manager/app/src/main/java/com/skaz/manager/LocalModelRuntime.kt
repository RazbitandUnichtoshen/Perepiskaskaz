package com.skaz.manager

import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Contents
import com.google.ai.edge.litertlm.ConversationConfig
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import com.google.ai.edge.litertlm.ThinkingConfig
import java.io.File

/**
 * Optional on-device LLM. Failure never prevents Telegram or the rule-based core from running.
 */
object LocalModelRuntime {
    private var engine: Engine? = null
    private var activeBackend: String = "none"

    @JvmStatic
    @Synchronized
    fun initialize(modelPath: String): String {
        if (engine != null) return activeBackend
        val model = File(modelPath)
        require(model.isFile && model.length() == 344671744L) {
            "Local model is missing or incomplete"
        }

        // Try GPU first; LiteRT-LM CPU remains the compatibility fallback.
        try {
            engine = createEngine(model.absolutePath, true)
            activeBackend = "GPU"
            return activeBackend
        } catch (_: Throwable) {
            closeEngine()
        }
        engine = createEngine(model.absolutePath, false)
        activeBackend = "CPU"
        return activeBackend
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
        )
        active.createConversation(config).use { conversation ->
            return conversation.sendMessage(userPrompt).text.orEmpty().trim()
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
