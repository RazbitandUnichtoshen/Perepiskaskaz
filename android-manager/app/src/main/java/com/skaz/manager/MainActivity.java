package com.skaz.manager;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.CheckBox;
import android.text.InputType;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import androidx.documentfile.provider.DocumentFile;
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class MainActivity extends Activity {
    private static final int PICK_LOG_FOLDER = 41;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView statusView;
    private TextView logView;
    private ScrollView logScroll;
    private boolean logsExpanded;
    private Uri logFolder;
    private EditText telegramTokenField;
    private EditText openRouterKeyField;
    private EditText modelField;
    private CheckBox openRouterEnabledCheckBox;
    private Button qwenToggleButton;
    private EditText githubDiagnosticsTokenField;
    private final Runnable statusRefresh = new Runnable() {
        @Override public void run() {
            refreshFiles();
            handler.postDelayed(this, 3000);
        }
    };

    @Override public void onResume() {
        super.onResume();
        handler.removeCallbacks(statusRefresh);
        handler.post(statusRefresh);
    }

    @Override public void onPause() {
        handler.removeCallbacks(statusRefresh);
        super.onPause();
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFF11151B);
        getWindow().setNavigationBarColor(0xFF11151B);
        logsExpanded = getPreferences(MODE_PRIVATE).getBoolean("logsExpanded", false);
        buildUi();
        if (state != null && state.getString("logFolder") != null) logFolder = Uri.parse(state.getString("logFolder"));
        else {
            String saved = getPreferences(MODE_PRIVATE).getString("logFolder", null);
            if (saved != null) logFolder = Uri.parse(saved);
        }
        showStatus("Сохрани токены и запусти Сказа прямо из приложения.");
        handler.postDelayed(this::refreshFiles, 500);
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        if (logFolder != null) out.putString("logFolder", logFolder.toString());
        super.onSaveInstanceState(out);
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(18), dp(20), dp(18), dp(16));
        root.setBackgroundColor(0xFF11151B);

        TextView title = new TextView(this);
        title.setText("ПУЛЬТ СКАЗА"); title.setTextColor(0xFFF0E6D2);
        title.setTextSize(25); title.setGravity(Gravity.CENTER_VERTICAL); title.setLetterSpacing(0.08f);
        root.addView(title, matchWrap());

        TextView subtitle = new TextView(this);
        subtitle.setText("Встроенный Python · автономное управление ботом");
        subtitle.setTextColor(0xFF9BA7B4); subtitle.setTextSize(14);
        subtitle.setPadding(0, dp(5), 0, dp(14)); root.addView(subtitle, matchWrap());

        statusView = new TextView(this);
        statusView.setTextColor(0xFFFFD78A); statusView.setTextSize(14);
        statusView.setPadding(dp(14), dp(12), dp(14), dp(12));
        statusView.setBackgroundColor(0xFF202833); root.addView(statusView, matchWrap());

        section(root, "АВТОНОМНАЯ РАБОТА");
        addButton(root, "РАЗРЕШЕНИЯ ПРИЛОЖЕНИЯ", v -> openAppSettings());
        addButton(root, "РАЗРЕШИТЬ УВЕДОМЛЕНИЯ О РАБОТЕ СКАЗА", v -> requestNotificationPermission());
        addButton(root, "РАЗРЕШИТЬ ФОНОВУЮ РАБОТУ", v -> requestBatteryExemption());
        addButton(root, "ПРОВЕРИТЬ СОСТОЯНИЕ", v -> runManager("status"));
        CheckBox bootStart = new CheckBox(this);
        bootStart.setText("Запускать Сказа после перезагрузки телефона");
        bootStart.setTextColor(0xFFD3D9E0);
        bootStart.setTextSize(13);
        bootStart.setChecked(getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                .getBoolean("auto_start", false));
        bootStart.setOnCheckedChangeListener((button, checked) ->
                getSharedPreferences("skaz_runtime", MODE_PRIVATE).edit()
                        .putBoolean("auto_start", checked).apply());
        root.addView(bootStart, matchWrap());

        section(root, "СЕКРЕТЫ И НАСТРОЙКИ");
        addSecretField(root, "Telegram Bot Token", true, 1);
        addSecretField(root, "OpenRouter API Key (необязательно — без него работает офлайн-ядро)", true, 2);
        addSecretField(root, "Модель OpenRouter (если подключён ключ)", false, 3);
        openRouterEnabledCheckBox = new CheckBox(this);
        openRouterEnabledCheckBox.setText("Использовать OpenRouter (выключи для теста только локальной Qwen3)");
        openRouterEnabledCheckBox.setTextColor(0xFFD3D9E0);
        openRouterEnabledCheckBox.setTextSize(13);
        openRouterEnabledCheckBox.setChecked(getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                .getBoolean("openrouter_enabled", true));
        openRouterEnabledCheckBox.setOnCheckedChangeListener((button, checked) ->
                getSharedPreferences("skaz_runtime", MODE_PRIVATE).edit()
                        .putBoolean("openrouter_enabled", checked).apply());
        root.addView(openRouterEnabledCheckBox, matchWrap());
        addSecretField(root, "GitHub token для архива памяти и диагностики (необязательно)", true, 4);

        section(root, "ЛОКАЛЬНАЯ МОДЕЛЬ (РАБОТАЕТ БЕЗ ИНТЕРНЕТА)");
        TextView localModelHelp = new TextView(this);
        localModelHelp.setText("Необязательная Qwen3 0.6B INT4 (~328 МиБ). Нужны 64-битный процессор и примерно 2 ГБ свободной RAM (старые 32-битные устройства используют встроенное ядро). Скачивается отдельно по нажатию; после загрузки перезапусти Сказа. Если телефон не подходит или памяти не хватает, бот продолжит работать на встроенном офлайн-ядре.");
        localModelHelp.setTextColor(0xFF9BA7B4); localModelHelp.setTextSize(12);
        root.addView(localModelHelp, matchWrap());
        qwenToggleButton = addButton(root, "ВКЛЮЧИТЬ QWEN", v -> toggleQwen());
        refreshQwenToggleButton();
        addButton(root, "СКАЧАТЬ ЛОКАЛЬНУЮ МОДЕЛЬ (~328 МБ)", v -> downloadLocalModel());
        addButton(root, "ОСТАНОВИТЬ СКАЗА И ПРОВЕРИТЬ QWEN3", v -> runQwenDiagnostic());
        TextView githubHelp = new TextView(this);
        githubHelp.setText("Нужен Fine-grained token только для Perepiskaskaz с разрешением Contents: Read and write. В приватный репозиторий отправляются gzip-сжатые, но НЕ зашифрованные архивы переписки: текст сообщений и ответы Сказа. Предыдущие версии архивов остаются в Git history; доступ к репозиторию ограничь доверенными людьми. Имена файлов используют SHA-256 digest чата, это не анонимизация. Отдельный журнал диагностики не содержит текстов сообщений и ключей. Сам токен хранится на телефоне в зашифрованном Android Keystore.");
        githubHelp.setTextColor(0xFF9BA7B4); githubHelp.setTextSize(12);
        root.addView(githubHelp, matchWrap());
        addButton(root, "СОХРАНИТЬ ТОКЕНЫ И НАСТРОЙКИ", v -> saveCredentials());
        addButton(root, "УДАЛИТЬ СОХРАНЁННЫЕ ТОКЕНЫ", v -> clearCredentials());

        section(root, "ЛИЧНЫЙ ЧАТ");
        addButton(root, "ОТКРЫТЬ ЧАТ СО СКАЗОМ", v ->
                startActivity(new Intent(this, ChatActivity.class)));

        section(root, "УПРАВЛЕНИЕ СКАЗОМ");
        addButton(root, "ОТКРЫТЬ ПАНЕЛЬ ВЛАДЕЛЬЦА", v ->
                startActivity(new Intent(this, OwnerPanelActivity.class)));
        addButton(root, "СКАЧАТЬ ПОСЛЕДНЮЮ ВЕРСИЮ СКАЗА", v -> runManager("update"));
        addButton(root, "ЗАПУСТИТЬ СКАЗА", v -> runManager("start"));
        addButton(root, "ОСТАНОВИТЬ", v -> runManager("stop"));
        addButton(root, "ПЕРЕЗАПУСТИТЬ", v -> runManager("restart"));

        section(root, "ЖУРНАЛ");
        addButton(root, "ВЫБРАТЬ ПАПКУ ЖУРНАЛА (ОДИН РАЗ)", v -> chooseLogFolder());
        addButton(root, "ОБНОВИТЬ ЖУРНАЛ", v -> refreshFiles());
        addButton(root, "ПОДЕЛИТЬСЯ ЖУРНАЛОМ", v -> shareLog());

        logView = new TextView(this);
        logView.setTextColor(0xFFD3D9E0); logView.setTextSize(12);
        logView.setTextIsSelectable(true); logView.setPadding(dp(12), dp(12), dp(12), dp(12));
        logView.setBackgroundColor(0xFF1A2029);
        logView.setText("Журнал появится после подключения.");
        addButton(root, "ПОКАЗАТЬ ЖУРНАЛ", v -> setLogsExpanded(!logsExpanded));
        logScroll = new ScrollView(this);
        logScroll.addView(logView);
        LinearLayout.LayoutParams logParams = new LinearLayout.LayoutParams(-1, dp(220));
        logParams.topMargin = dp(8);
        root.addView(logScroll, logParams);
        logScroll.setVisibility(logsExpanded ? View.VISIBLE : View.GONE);
        updateLogToggleLabel(root);

        ScrollView page = new ScrollView(this);
        page.addView(root);
        setContentView(page);
    }

    private void section(LinearLayout root, String text) {
        TextView t = new TextView(this); t.setText(text); t.setTextColor(0xFFD8C7A1);
        t.setTextSize(12); t.setPadding(0, dp(16), 0, dp(4)); root.addView(t, matchWrap());
    }

    private Button addButton(LinearLayout root, String label, View.OnClickListener listener) {
        Button b = new Button(this); b.setText(label); b.setTextSize(12);
        b.setTextColor(0xFFF0E6D2); b.setAllCaps(false);
        b.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF344354));
        LinearLayout.LayoutParams p = matchWrap(); p.topMargin = dp(5);
        root.addView(b, p); b.setOnClickListener(listener);
        return b;
    }

    private void refreshQwenToggleButton() {
        if (qwenToggleButton == null) return;
        boolean enabled = getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                .getBoolean("local_model_enabled", true);
        boolean ready = LocalModelManager.isReady(this);
        qwenToggleButton.setText(enabled
                ? (ready ? "ВЫКЛЮЧИТЬ QWEN (СЕЙЧАС ВКЛЮЧЕНА)" : "ВЫКЛЮЧИТЬ QWEN (МОДЕЛЬ НЕ СКАЧАНА)")
                : "ВКЛЮЧИТЬ QWEN");
    }

    private void toggleQwen() {
        boolean enabled = getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                .getBoolean("local_model_enabled", true);
        boolean next = !enabled;
        if (next && !LocalModelManager.supportsRuntime()) {
            showStatus("Это устройство не поддерживает локальную Qwen3: нужен 64-битный процессор.");
            return;
        }
        boolean saved = getSharedPreferences("skaz_runtime", MODE_PRIVATE).edit()
                .putBoolean("local_model_enabled", next).commit();
        if (!saved) {
            showStatus("Не удалось сохранить переключатель Qwen.");
            return;
        }
        refreshQwenToggleButton();
        if (next && !LocalModelManager.isReady(this)) {
            showStatus("Qwen включена, но модель ещё не скачана. Скачай её ниже, затем перезапусти Сказа.");
        } else {
            showStatus(next
                    ? "Qwen включена. Перезапусти Сказа, чтобы подключить локальную модель."
                    : "Qwen выключена. Сказ будет использовать доступный другой способ ответа и офлайн-ядро.");
        }
    }


    private void addSecretField(LinearLayout root, String label, boolean secret, int which) {
        TextView title = new TextView(this);
        title.setText(label);
        title.setTextColor(0xFFD3D9E0);
        title.setTextSize(13);
        title.setPadding(0, dp(9), 0, dp(3));
        root.addView(title, matchWrap());

        EditText field = new EditText(this);
        field.setSingleLine(true);
        if (secret) field.setSaveEnabled(false);
        field.setTextColor(0xFFF0E6D2);
        field.setHintTextColor(0xFF8995A3);
        field.setHint(secret ? "Вставь значение — оно будет сохранено зашифрованным" : "openrouter/free");
        field.setTextSize(14);
        field.setPadding(dp(12), dp(8), dp(12), dp(8));
        field.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF8995A3));
        field.setInputType(secret
                ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                : InputType.TYPE_CLASS_TEXT);
        if (which == 1) telegramTokenField = field;
        else if (which == 2) openRouterKeyField = field;
        else if (which == 4) githubDiagnosticsTokenField = field;
        else modelField = field;
        String saved = "";
        try {
            saved = CredentialStore.get(this, which == 1 ? "telegram_token" :
                    which == 2 ? "openrouter_key" :
                    which == 4 ? "github_diagnostics_token" : "openrouter_model");
        } catch (Exception e) {
            showStatus("Не удалось расшифровать сохранённую настройку. Проверь хранилище токенов.");
        }
        if (saved != null && !saved.isEmpty()) field.setText(saved);
        else if (which == 3) field.setText("openrouter/free");
        root.addView(field, matchWrap());

        if (secret) {
            CheckBox reveal = new CheckBox(this);
            reveal.setText("Показать значение");
            reveal.setTextColor(0xFF9BA7B4);
            reveal.setTextSize(12);
            reveal.setOnCheckedChangeListener((button, checked) -> field.setInputType(
                    checked ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                            : InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD));
            root.addView(reveal, matchWrap());
        }
    }


    private void downloadLocalModel() {
        try {
            if (LocalModelManager.isReady(this)) {
                showStatus("Локальная модель уже загружена. Перезапусти Сказа, чтобы подключить её.");
                return;
            }
            long id = LocalModelManager.enqueueDownload(this);
            if (id == -1L) {
                showStatus("Локальная модель уже готова. Перезапусти Сказа.");
            } else {
                showStatus("Загрузка модели началась. Android покажет ход загрузки в уведомлениях. После завершения перезапусти Сказа.");
            }
        } catch (Exception e) {
            showStatus("Не удалось начать загрузку локальной модели: " + e.getMessage());
        }
    }

    private void runQwenDiagnostic() {
        if (!LocalModelManager.supportsRuntime()) {
            showStatus("QWEN FAILED · этому устройству нужен 64-битный процессор.");
            return;
        }
        if (!LocalModelManager.isReady(this)) {
            showStatus("QWEN NOT READY · сначала скачай локальную модель.");
            return;
        }
        // The probe can use close to 2 GiB RAM. Stop the Telegram service first.
        showStatus("Останавливаю Сказа перед отдельной проверкой Qwen3…");
        stopService(new Intent(this, BotRuntimeService.class));
        handler.postDelayed(() -> new Thread(() -> {
            String report;
            try {
                report = LocalModelRuntime.diagnosticProbe(
                        LocalModelManager.modelFile(this).getAbsolutePath());
            } catch (Throwable error) {
                report = "QWEN FAILED · " + error.getClass().getSimpleName()
                        + " · output_not_saved=true";
            }
            final String result = report;
            try {
                java.io.File directory = new java.io.File(getFilesDir(), "skaz");
                if (!directory.exists()) directory.mkdirs();
                java.io.File reportFile = new java.io.File(directory, "qwen_self_test.txt");
                try (java.io.FileOutputStream output = new java.io.FileOutputStream(reportFile, true)) {
                    String entry = System.currentTimeMillis() + " UTC-ms · " + result + "\n";
                    output.write(entry.getBytes(StandardCharsets.UTF_8));
                }
                java.io.File statusFile = new java.io.File(directory, "status.txt");
                try (java.io.FileOutputStream output = new java.io.FileOutputStream(statusFile, false)) {
                    output.write((result + "\n").getBytes(StandardCharsets.UTF_8));
                }
            } catch (Exception ignored) {
                // The result is still shown in the app even if the report file cannot be written.
            }
            handler.post(() -> showStatus(result + " · Сказа можно запустить снова."));
        }, "skaz-qwen-diagnostic").start(), 2200);
    }

    private void saveCredentials() {
        String telegram = telegramTokenField.getText().toString().trim();
        String openRouter = openRouterKeyField.getText().toString().trim();
        String model = modelField.getText().toString().trim();
        String githubToken = githubDiagnosticsTokenField.getText().toString().trim();
        try {
            if (!telegram.isEmpty()) CredentialStore.put(this, "telegram_token", telegram);
            if (!openRouter.isEmpty()) CredentialStore.put(this, "openrouter_key", openRouter);
            CredentialStore.put(this, "openrouter_model", model.isEmpty() ? "openrouter/free" : model);
            getSharedPreferences("skaz_runtime", MODE_PRIVATE).edit()
                    .putBoolean("openrouter_enabled", openRouterEnabledCheckBox.isChecked()).commit();
            if (!githubToken.isEmpty()) CredentialStore.put(this, "github_diagnostics_token", githubToken);
            showStatus("Настройки сохранены в зашифрованном хранилище Android. Перезапусти Сказа, чтобы новые ключи вступили в силу.");
            Toast.makeText(this, "Сохранено на этом устройстве", Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            showStatus("Не удалось безопасно сохранить настройки: " + e.getMessage());
        }
    }

    private void clearCredentials() {
        stopService(new Intent(this, BotRuntimeService.class));
        CredentialStore.clear(this);
        telegramTokenField.setText("");
        openRouterKeyField.setText("");
        modelField.setText("openrouter/free");
        githubDiagnosticsTokenField.setText("");
        showStatus("Сохранённые токены удалены с этого устройства.");
    }

    private void openAppSettings() {
        try {
            Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.parse("package:" + getPackageName()));
            startActivity(i);
        } catch (Exception e) { showStatus("Не удалось открыть настройки разрешений: " + e.getMessage()); }
    }

    private void requestNotificationPermission() {
        if (android.os.Build.VERSION.SDK_INT < 33) {
            showStatus("На этой версии Android отдельное разрешение на уведомления не требуется.");
            return;
        }
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) {
            showStatus("Уведомления уже разрешены.");
            return;
        }
        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 42);
    }

    private void requestBatteryExemption() {
        try {
            Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
            i.setData(Uri.parse("package:" + getPackageName()));
            startActivity(i);
        } catch (Exception e) {
            try { startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)); }
            catch (Exception ignored) { showStatus("Открой настройки батареи Android вручную."); }
        }
    }

    private void runManager(String action) {
        Intent service = new Intent(this, BotRuntimeService.class);
        if ("start".equals(action)) {
            try {
                if (CredentialStore.get(this, "telegram_token").trim().isEmpty()) {
                    showStatus("Сначала сохрани Telegram Bot Token. OpenRouter API Key необязателен.");
                    return;
                }
            } catch (Exception e) {
                showStatus("Не удалось прочитать защищённые настройки: " + e.getMessage());
                return;
            }
            service.setAction(BotRuntimeService.ACTION_TELEGRAM_BOT);
            try {
                String currentMode = getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                        .getString("runtime_mode", "");
                if (BotRuntimeService.ACTION_LOCAL_CHAT.equals(currentMode)) {
                    // The local-only worker has no Telegram client. Restart it explicitly
                    // in bot mode instead of silently reusing the wrong runtime.
                    stopService(service);
                    handler.postDelayed(() -> {
                        try {
                            if (android.os.Build.VERSION.SDK_INT >= 26) startForegroundService(service);
                            else startService(service);
                            showStatus("Запускаю Telegram-службу Сказа. Локальный чат останется доступен.");
                            handler.postDelayed(this::refreshFiles, 2500);
                        } catch (Exception error) {
                            showStatus("Android не разрешил запуск фоновой службы: " + error.getMessage());
                        }
                    }, 600);
                } else {
                    if (android.os.Build.VERSION.SDK_INT >= 26) startForegroundService(service);
                    else startService(service);
                    showStatus("Запускаю встроенный Python и Сказа. Termux не требуется.");
                    handler.postDelayed(this::refreshFiles, 2500);
                }
            } catch (Exception e) {
                showStatus("Android не разрешил запуск фоновой службы: " + e.getMessage());
            }
            return;
        }
        if ("stop".equals(action)) {
            stopService(service);
            showStatus("Команда остановки отправлена.");
            return;
        }
        if ("restart".equals(action)) {
            stopService(service);
            handler.postDelayed(() -> runManager("start"), 700);
            showStatus("Перезапускаю Сказа…");
            return;
        }
        if ("update".equals(action)) {
            // The source repository is private. Never embed a personal GitHub token in the APK.
            try {
                Uri updates = Uri.parse("https://github.com/RazbitandUnichtoshen/Perepiskaskaz/actions/workflows/android-manager.yml");
                startActivity(new Intent(Intent.ACTION_VIEW, updates));
                showStatus("Открыл страницу сборок. Выбери последний успешный запуск и скачай skaz-manager-release-apk. Установи APK поверх текущего приложения — сохранённые токены и данные останутся.");
            } catch (Exception e) {
                showStatus("Не удалось открыть страницу обновлений: " + e.getMessage());
            }
            return;
        }
        if ("status".equals(action)) {
            String status = getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                    .getString("status", "Состояние ещё не определено. Нажми «Запустить Сказа».");
            showStatus(status);
            refreshFiles();
        }
    }

    private void chooseLogFolder() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(i, PICK_LOG_FOLDER);
    }

    // The value is explicitly masked to the two persistable URI grant flags.
    @SuppressLint("WrongConstant")
    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_LOG_FOLDER && resultCode == RESULT_OK && data != null) {
            logFolder = data.getData();
            int flags = data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            try { getContentResolver().takePersistableUriPermission(logFolder, flags); } catch (Exception ignored) {}
            getPreferences(MODE_PRIVATE).edit().putString("logFolder", logFolder.toString()).apply();
            showStatus("Папка журнала подключена. Теперь она будет доступна после перезапуска приложения.");
            refreshFiles();
        }
    }

    private void setLogsExpanded(boolean expanded) {
        logsExpanded = expanded;
        getPreferences(MODE_PRIVATE).edit().putBoolean("logsExpanded", expanded).apply();
        if (logScroll != null) logScroll.setVisibility(expanded ? View.VISIBLE : View.GONE);
        updateLogToggleLabel(null);
    }

    private void updateLogToggleLabel(LinearLayout root) {
        // Find the journal toggle by its stable label instead of retaining another view field.
        if (root != null) {
            for (int i = 0; i < root.getChildCount(); i++) {
                View child = root.getChildAt(i);
                if (child instanceof Button) {
                    Button button = (Button) child;
                    if ("ПОКАЗАТЬ ЖУРНАЛ".contentEquals(button.getText())
                            || "СКРЫТЬ ЖУРНАЛ".contentEquals(button.getText())) {
                        button.setText(logsExpanded ? "СКРЫТЬ ЖУРНАЛ" : "ПОКАЗАТЬ ЖУРНАЛ");
                        return;
                    }
                }
            }
        }
        // The toggle is immediately before the journal ScrollView.
        if (logScroll != null && logScroll.getParent() instanceof LinearLayout) {
            LinearLayout parent = (LinearLayout) logScroll.getParent();
            int index = parent.indexOfChild(logScroll) - 1;
            if (index >= 0 && parent.getChildAt(index) instanceof Button) {
                ((Button) parent.getChildAt(index)).setText(logsExpanded ? "СКРЫТЬ ЖУРНАЛ" : "ПОКАЗАТЬ ЖУРНАЛ");
            }
        }
    }

    private void refreshFiles() {
        java.io.File embeddedLog = new java.io.File(new java.io.File(getFilesDir(), "skaz"), "bot.log");
        java.io.File statusFile = new java.io.File(new java.io.File(getFilesDir(), "skaz"), "status.txt");
        if (statusFile.isFile()) {
            try (BufferedReader statusReader = new BufferedReader(new InputStreamReader(
                    new java.io.FileInputStream(statusFile), StandardCharsets.UTF_8))) {
                String runtimeStatus = statusReader.readLine();
                if (runtimeStatus != null && !runtimeStatus.trim().isEmpty()) showStatus(runtimeStatus.trim());
            } catch (Exception e) {
                showStatus("Не удалось прочитать состояние Сказа: " + e.getMessage());
            }
        } else {
            String savedStatus = getSharedPreferences("skaz_runtime", MODE_PRIVATE).getString("status", "");
            if (!savedStatus.isEmpty()) showStatus(savedStatus);
        }
        try {
            java.io.File runtimeDir = new java.io.File(getFilesDir(), "skaz");
            StringBuilder out = new StringBuilder();
            String[] logNames = {
                    "bot.log.2", "bot.log.1", "bot.log",
                    "diagnostics.jsonl.2", "diagnostics.jsonl.1", "diagnostics.jsonl",
                    "qwen_self_test.txt"
            };
            for (String name : logNames) {
                java.io.File file = new java.io.File(runtimeDir, name);
                if (!file.isFile()) continue;
                if (name.startsWith("diagnostics")) out.append("\n--- ДИАГНОСТИКА (").append(name).append(") ---\n");
                else if (name.equals("qwen_self_test.txt")) out.append("\n--- ПРЯМАЯ ПРОВЕРКА QWEN3 (без текста ответов) ---\n");
                else out.append("\n--- ЖУРНАЛ (").append(name).append(") ---\n");
                try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                        new java.io.FileInputStream(file), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = reader.readLine()) != null) out.append(line).append('\n');
                }
            }
            if (out.length() > 0) {
                if (logView != null) logView.setText(tail(out.toString(), 24000));
                return;
            }
        } catch (Exception e) {
            showStatus("Не удалось прочитать журналы Сказа: " + e.getMessage());
        }
        if (logFolder == null) {
            if (logView != null) logView.setText("Встроенный журнал появится после запуска Сказа.");
            return;
        }
        try {
            DocumentFile tree = DocumentFile.fromTreeUri(this, logFolder);
            DocumentFile folder = tree == null ? null : tree.findFile("SkazManager");
            if (folder == null) folder = tree;
            String status = readDocument(folder, "status.txt");
            String log = readDocument(folder, "bot.log");
            if (!status.isEmpty()) showStatus(status.trim());
            if (logView != null) logView.setText(log.isEmpty() ? "Журнал пока пуст." : tail(log, 16000));
        } catch (Exception e) { showStatus("Нет доступа к папке журнала. Выбери её повторно."); }
    }

    private String readDocument(DocumentFile folder, String name) throws Exception {
        if (folder == null) return "";
        DocumentFile file = folder.findFile(name);
        if (file == null || !file.isFile()) return "";
        try (InputStream in = getContentResolver().openInputStream(file.getUri());
             BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            StringBuilder out = new StringBuilder(); String line;
            while ((line = reader.readLine()) != null) out.append(line).append('\n');
            return out.toString();
        }
    }

    private void shareLog() {
        String log = logView.getText().toString();
        if (log.isEmpty() || log.startsWith("Журнал") || log.startsWith("Для чтения")) {
            Toast.makeText(this, "Сначала обнови журнал", Toast.LENGTH_SHORT).show(); return;
        }
        Intent share = new Intent(Intent.ACTION_SEND); share.setType("text/plain");
        share.putExtra(Intent.EXTRA_SUBJECT, "Журнал работы Сказа");
        share.putExtra(Intent.EXTRA_TEXT, tail(log, 16000));
        startActivity(Intent.createChooser(share, "Отправить журнал"));
    }

    private void showStatus(String s) { if (statusView != null) statusView.setText(s); }
    private String tail(String s, int max) { return s.length() <= max ? s : s.substring(s.length() - max); }
    private LinearLayout.LayoutParams matchWrap() { return new LinearLayout.LayoutParams(-1, -2); }
    private int dp(int v) { return (int)(v * getResources().getDisplayMetrics().density + 0.5f); }
}