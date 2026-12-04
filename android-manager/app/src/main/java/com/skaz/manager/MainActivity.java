package com.skaz.manager;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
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
    private static final String TERMUX_PACKAGE = "com.termux";
    private static final String TERMUX_HOME = "/data/data/com.termux/files/home";
    private static final String SCRIPT = TERMUX_HOME + "/Perepiskaskaz/android-manager/termux/skaz-manager.sh";
    private static final String BASH = "/data/data/com.termux/files/usr/bin/bash";
    private static final String TERMUX_CONFIG = "mkdir -p ~/.termux && grep -qxF 'allow-external-apps=true' ~/.termux/termux.properties 2>/dev/null || echo 'allow-external-apps=true' >> ~/.termux/termux.properties\ntermux-reload-settings";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView statusView;
    private TextView logView;
    private Uri logFolder;
    private EditText telegramTokenField;
    private EditText openRouterKeyField;
    private EditText modelField;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFF11151B);
        getWindow().setNavigationBarColor(0xFF11151B);
        buildUi();
        if (state != null && state.getString("logFolder") != null) logFolder = Uri.parse(state.getString("logFolder"));
        else {
            String saved = getPreferences(MODE_PRIVATE).getString("logFolder", null);
            if (saved != null) logFolder = Uri.parse(saved);
        }
        showStatus("Сначала выполни подключение. После этого управление будет в один тап.");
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
        subtitle.setText("Подключение, разрешения и управление ботом");
        subtitle.setTextColor(0xFF9BA7B4); subtitle.setTextSize(14);
        subtitle.setPadding(0, dp(5), 0, dp(14)); root.addView(subtitle, matchWrap());

        statusView = new TextView(this);
        statusView.setTextColor(0xFFFFD78A); statusView.setTextSize(14);
        statusView.setPadding(dp(14), dp(12), dp(14), dp(12));
        statusView.setBackgroundColor(0xFF202833); root.addView(statusView, matchWrap());

        section(root, "ПЕРВОЕ ПОДКЛЮЧЕНИЕ");
        addButton(root, "1 · ОТКРЫТЬ TERMUX", v -> openPackage(TERMUX_PACKAGE));
        addButton(root, "2 · СКОПИРОВАТЬ НАСТРОЙКУ TERMUX", v -> copyTermuxConfig());
        addButton(root, "3 · РАЗРЕШЕНИЯ ПУЛЬТА", v -> openAppSettings());
        addButton(root, "4 · ФОНОВАЯ РАБОТА / БЕЗ ОГРАНИЧЕНИЙ", v -> requestBatteryExemption());
        addButton(root, "5 · АВТОНАСТРОИТЬ TERMUX", v -> runManager("setup"));
        addButton(root, "ПРОВЕРИТЬ ПОДКЛЮЧЕНИЕ", v -> runManager("status"));

        section(root, "СЕКРЕТЫ И НАСТРОЙКИ");
        addSecretField(root, "Telegram Bot Token", true, 1);
        addSecretField(root, "OpenRouter API Key", true, 2);
        addSecretField(root, "Модель OpenRouter", false, 3);
        addButton(root, "СОХРАНИТЬ ТОКЕНЫ И НАСТРОЙКИ", v -> saveCredentials());
        addButton(root, "УДАЛИТЬ СОХРАНЁННЫЕ ТОКЕНЫ", v -> clearCredentials());

        section(root, "УПРАВЛЕНИЕ СКАЗОМ");
        addButton(root, "ОБНОВИТЬ И ПЕРЕЗАПУСТИТЬ", v -> runManager("update"));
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
        ScrollView logScroll = new ScrollView(this);
        logScroll.addView(logView);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, 0, 1f);
        lp.topMargin = dp(8); root.addView(logScroll, lp);

        ScrollView page = new ScrollView(this);
        page.addView(root);
        setContentView(page);
    }

    private void section(LinearLayout root, String text) {
        TextView t = new TextView(this); t.setText(text); t.setTextColor(0xFFD8C7A1);
        t.setTextSize(12); t.setPadding(0, dp(16), 0, dp(4)); root.addView(t, matchWrap());
    }

    private void addButton(LinearLayout root, String label, View.OnClickListener listener) {
        Button b = new Button(this); b.setText(label); b.setTextSize(12);
        b.setTextColor(0xFFF0E6D2); b.setAllCaps(false);
        b.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF344354));
        LinearLayout.LayoutParams p = matchWrap(); p.topMargin = dp(5);
        root.addView(b, p); b.setOnClickListener(listener);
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
        else modelField = field;
        String saved = CredentialStore.get(this, which == 1 ? "telegram_token" :
                which == 2 ? "openrouter_key" : "openrouter_model");
        if (saved != null && !saved.isEmpty()) field.setText(saved);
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

    private void saveCredentials() {
        String telegram = telegramTokenField.getText().toString().trim();
        String openRouter = openRouterKeyField.getText().toString().trim();
        String model = modelField.getText().toString().trim();
        try {
            if (!telegram.isEmpty()) CredentialStore.put(this, "telegram_token", telegram);
            if (!openRouter.isEmpty()) CredentialStore.put(this, "openrouter_key", openRouter);
            CredentialStore.put(this, "openrouter_model", model.isEmpty() ? "openrouter/free" : model);
            showStatus("Настройки сохранены в зашифрованном хранилище Android. Пустые поля секретов не перезаписывают прежние значения.");
            Toast.makeText(this, "Сохранено на этом устройстве", Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            showStatus("Не удалось безопасно сохранить настройки: " + e.getMessage());
        }
    }

    private void clearCredentials() {
        CredentialStore.clear(this);
        telegramTokenField.setText("");
        openRouterKeyField.setText("");
        modelField.setText("openrouter/free");
        showStatus("Сохранённые токены удалены с этого устройства.");
    }

    private void copyTermuxConfig() {
        ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        cm.setPrimaryClip(ClipData.newPlainText("Termux setting", TERMUX_CONFIG));
        showStatus("Команда скопирована. Открой Termux, вставь её один раз и нажми Enter.");
        openPackage(TERMUX_PACKAGE);
    }

    private void openAppSettings() {
        try {
            Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.parse("package:" + getPackageName()));
            startActivity(i);
        } catch (Exception e) { showStatus("Не удалось открыть настройки разрешений: " + e.getMessage()); }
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

    private void openPackage(String pkg) {
        try {
            Intent i = getPackageManager().getLaunchIntentForPackage(pkg);
            if (i != null) startActivity(i);
            else if (TERMUX_PACKAGE.equals(pkg)) showStatus("Termux не установлен. Установи официальную версию Termux, затем вернись сюда.");
        } catch (Exception e) { showStatus("Не удалось открыть приложение: " + e.getMessage()); }
    }

    private void runManager(String action) {
        if (!isPackageInstalled(TERMUX_PACKAGE)) {
            showStatus("Termux не найден. Установи Termux из F-Droid или официального GitHub-релиза.");
            return;
        }
        try {
            Intent intent = new Intent("com.termux.RUN_COMMAND");
            intent.setComponent(new ComponentName(TERMUX_PACKAGE, "com.termux.app.RunCommandService"));
            intent.putExtra("com.termux.RUN_COMMAND_PATH", BASH);
            intent.putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"-lc", "bash '" + SCRIPT + "' " + action});
            intent.putExtra("com.termux.RUN_COMMAND_WORKDIR", TERMUX_HOME);
            intent.putExtra("com.termux.RUN_COMMAND_BACKGROUND", true);
            intent.putExtra("com.termux.RUN_COMMAND_COMMAND_LABEL", "Пульт Сказа: " + action);
            startService(intent);
            showStatus("Команда «" + action + "» отправлена. Проверяю результат…");
            handler.postDelayed(this::refreshFiles, 1800);
            handler.postDelayed(this::refreshFiles, 4500);
        } catch (SecurityException e) {
            showStatus("Termux отклонил запуск. Сначала разреши внешние команды в Termux и доступ «Запуск команд в Termux».");
        } catch (Exception e) { showStatus("Ошибка связи с Termux: " + e.getMessage()); }
    }

    private void chooseLogFolder() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(i, PICK_LOG_FOLDER);
    }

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

    private void refreshFiles() {
        if (logFolder == null) {
            if (logView != null) logView.setText("Для чтения журнала один раз выбери папку Download. Остальное управление работает без неё.");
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

    private boolean isPackageInstalled(String pkg) {
        try { getPackageManager().getPackageInfo(pkg, PackageManager.GET_ACTIVITIES); return true; }
        catch (PackageManager.NameNotFoundException e) { return false; }
    }
    private void showStatus(String s) { if (statusView != null) statusView.setText(s); }
    private String tail(String s, int max) { return s.length() <= max ? s : s.substring(s.length() - max); }
    private LinearLayout.LayoutParams matchWrap() { return new LinearLayout.LayoutParams(-1, -2); }
    private int dp(int v) { return (int)(v * getResources().getDisplayMetrics().density + 0.5f); }
}