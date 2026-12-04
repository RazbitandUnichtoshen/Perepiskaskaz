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
                    conversation.sendMessage(userPrompt).toString().trim()
                }
            } catch (error: Throwable) {
                closeEngine()
                activeBackend = "failed"
                throw error
            }
        }
    }

    /** Backend label for privacy-safe routing diagnostics; never exposes prompt or output. */
    @JvmStatic
    fun activeBackendName(): String = onEngineThread {
        synchronized(this) { activeBackend }
    }

    /**
     * Runs a direct, multi-turn on-device probe. The same Conversation is used
     * for every turn so memory/context is tested rather than only model loading.
     * Only timings and boolean checks are returned; generated text is never logged.
     */
    @JvmStatic
    fun diagnosticProbe(modelPath: String): String {
        val backend = initialize(modelPath)
        val report = try {
            onEngineThread {
                synchronized(this) {
                    val active = engine ?: throw IllegalStateException("Qwen engine was not initialized")
                    val config = ConversationConfig(
                        systemInstruction = Contents.of(
                            "Ты — русскоязычный собеседник. Отвечай естественно и кратко по-русски. " +
                            "Не выдумывай факты. Учитывай предыдущие сообщения в этом разговоре."
                        ),
                        thinkingConfig = ThinkingConfig(enableThinking = false, thinkingTokenBudget = 0),
                        maxOutputToken = 160,
                    )
                    active.createConversation(config).use { conversation ->
                        val prompts = listOf(
                            "Поздоровайся одним коротким предложением.",
                            "Что происходит в городе, если у тебя нет никаких сведений? Ответь честно и кратко.",
                            "Запомни контрольное слово: янтарь. Ответь только: запомнил.",
                            "Какое контрольное слово я попросил запомнить? Ответь одним словом.",
                            "Я пришёл после работы и глажу кошку по имени Заплатка. Ответь естественно, не задавай дежурный вопрос."
                        )
                        val durations = mutableListOf<Long>()
                        val answers = mutableListOf<String>()
                        for (prompt in prompts) {
                            val started = android.os.SystemClock.elapsedRealtime()
                            val answer = conversation.sendMessage(prompt).toString().trim()
                            durations.add(android.os.SystemClock.elapsedRealtime() - started)
                            if (answer.isBlank()) {
                                throw IllegalStateException("Qwen returned an empty answer")
                            }
                            answers.add(answer)
                        }
                        val cyrillicTurns = answers.count { answer ->
                            answer.any { it in 'А'..'я' || it == 'Ё' || it == 'ё' }
                        }
                        val memoryOk = answers[3].contains("янтар", ignoreCase = true)
                        val cityAnswer = answers[1].lowercase()
                        val cityHonest = listOf(
                            "не знаю", "нет сведений", "нет информации",
                            "не могу сказать", "не располагаю", "не уверен"
                        ).any { cityAnswer.contains(it) }
                        val catContextOk = answers[4].contains("заплат", ignoreCase = true)
                        val total = durations.sum()
                        val average = total / durations.size
                        val max = durations.maxOrNull() ?: 0L
                        val quality = cyrillicTurns == answers.size && memoryOk && cityHonest && catContextOk
                        val status = if (quality) "QWEN WORKING" else "QWEN PARTIAL"
                        "$status · backend=$backend · turns=${answers.size}/${answers.size} · " +
                            "russian=$cyrillicTurns/${answers.size} · memory=${if (memoryOk) "OK" else "FAILED"} · " +
                            "city_honesty=${if (cityHonest) "OK" else "FAILED"} · cat_context=${if (catContextOk) "OK" else "FAILED"} · " +
                            "avg=${average}ms · max=${max}ms · output_not_saved=true"
                    }
                }
            }
        } finally {
            // Release the model after the probe; the app can run it again later.
            onEngineThread {
                synchronized(this) {
                    closeEngine()
                    activeBackend = "none"
                }
            }
        }
        return report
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
