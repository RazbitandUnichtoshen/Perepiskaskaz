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
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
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

    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView statusView;
    private TextView logView;
    private Uri logFolder;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFF11151B);
        getWindow().setNavigationBarColor(0xFF11151B);
        buildUi();
        if (state != null && state.getString("logFolder") != null) {
            logFolder = Uri.parse(state.getString("logFolder"));
        } else {
            String saved = getPreferences(MODE_PRIVATE).getString("logFolder", null);
            if (saved != null) logFolder = Uri.parse(saved);
        }
        showStatus("Пульт готов. Подключи Termux и выбери папку журнала.");
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        if (logFolder != null) out.putString("logFolder", logFolder.toString());
        super.onSaveInstanceState(out);
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(18), dp(24), dp(18), dp(16));
        root.setBackgroundColor(0xFF11151B);

        TextView title = new TextView(this);
        title.setText("ПУЛЬТ СКАЗА");
        title.setTextColor(0xFFF0E6D2);
        title.setTextSize(25);
        title.setGravity(Gravity.CENTER_VERTICAL);
        title.setLetterSpacing(0.08f);
        root.addView(title, matchWrap());

        TextView subtitle = new TextView(this);
        subtitle.setText("Управление ботом на этом телефоне");
        subtitle.setTextColor(0xFF9BA7B4);
        subtitle.setTextSize(14);
        subtitle.setPadding(0, dp(5), 0, dp(18));
        root.addView(subtitle, matchWrap());

        statusView = new TextView(this);
        statusView.setTextColor(0xFFFFD78A);
        statusView.setTextSize(14);
        statusView.setPadding(dp(14), dp(12), dp(14), dp(12));
        statusView.setBackgroundColor(0xFF202833);
        root.addView(statusView, matchWrap());

        addButton(root, "ОБНОВИТЬ И ПЕРЕЗАПУСТИТЬ", v -> runManager("update"));
        addButton(root, "ЗАПУСТИТЬ СКАЗА", v -> runManager("start"));
        addButton(root, "ОСТАНОВИТЬ", v -> runManager("stop"));
        addButton(root, "ПРОВЕРИТЬ СОСТОЯНИЕ", v -> {
            runManager("status");
            handler.postDelayed(this::refreshFiles, 1400);
        });
        addButton(root, "ВЫБРАТЬ ПАПКУ ЖУРНАЛА", v -> chooseLogFolder());
        addButton(root, "ОБНОВИТЬ ЖУРНАЛ", v -> refreshFiles());
        addButton(root, "ПОДЕЛИТЬСЯ ЖУРНАЛОМ", v -> shareLog());

        TextView logTitle = new TextView(this);
        logTitle.setText("ПОСЛЕДНИЕ СОБЫТИЯ");
        logTitle.setTextColor(0xFFD8C7A1);
        logTitle.setTextSize(12);
        logTitle.setPadding(0, dp(12), 0, dp(6));
        root.addView(logTitle, matchWrap());

        logView = new TextView(this);
        logView.setTextColor(0xFFD3D9E0);
        logView.setTextSize(12);
        logView.setTextIsSelectable(true);
        logView.setPadding(dp(12), dp(12), dp(12), dp(12));
        logView.setBackgroundColor(0xFF1A2029);
        logView.setText("Журнал появится здесь после запуска бота.");
        ScrollView scroll = new ScrollView(this);
        scroll.addView(logView);
        LinearLayout.LayoutParams scrollParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f);
        scrollParams.topMargin = dp(4);
        root.addView(scroll, scrollParams);

        setContentView(root);
    }

    private void addButton(LinearLayout root, String label, View.OnClickListener listener) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextSize(12);
        button.setTextColor(0xFFF0E6D2);
        button.setAllCaps(false);
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF344354));
        LinearLayout.LayoutParams p = matchWrap();
        p.topMargin = dp(7);
        root.addView(button, p);
        button.setOnClickListener(listener);
    }

    private void runManager(String action) {
        if (!isPackageInstalled(TERMUX_PACKAGE)) {
            showStatus("Termux не найден. Установи Termux из F-Droid или GitHub.");
            return;
        }
        try {
            Intent intent = new Intent("com.termux.RUN_COMMAND");
            intent.setComponent(new ComponentName(TERMUX_PACKAGE, "com.termux.app.RunCommandService"));
            intent.putExtra("com.termux.RUN_COMMAND_PATH", BASH);
            intent.putExtra("com.termux.RUN_COMMAND_ARGUMENTS",
                    new String[]{"-lc", "bash '" + SCRIPT + "' " + action});
            intent.putExtra("com.termux.RUN_COMMAND_WORKDIR", TERMUX_HOME);
            intent.putExtra("com.termux.RUN_COMMAND_BACKGROUND", true);
            intent.putExtra("com.termux.RUN_COMMAND_COMMAND_LABEL", "Пульт Сказа: " + action);
            startService(intent);
            showStatus("Команда отправлена: " + action + ". Обновляю состояние…");
            handler.postDelayed(this::refreshFiles, 2200);
            handler.postDelayed(this::refreshFiles, 5500);
        } catch (SecurityException e) {
            showStatus("Нет разрешения. В настройках Android открой Пульт Сказа → Разрешения → Дополнительные разрешения → «Запуск команд в Termux».");
        } catch (Exception e) {
            showStatus("Не удалось обратиться к Termux: " + e.getMessage());
        }
    }

    private void chooseLogFolder() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, PICK_LOG_FOLDER);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_LOG_FOLDER && resultCode == RESULT_OK && data != null) {
            logFolder = data.getData();
            int flags = data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            getContentResolver().takePersistableUriPermission(logFolder, flags);
            getPreferences(MODE_PRIVATE).edit().putString("logFolder", logFolder.toString()).apply();
            showStatus("Папка выбрана. В ней должен появиться каталог SkazManager.");
            refreshFiles();
        }
    }

    private void refreshFiles() {
        if (logFolder == null) {
            logView.setText("Сначала выбери папку Download/SkazManager через кнопку выше.");
            return;
        }
        try {
            DocumentFile tree = DocumentFile.fromTreeUri(this, logFolder);
            DocumentFile folder = tree == null ? null : tree.findFile("SkazManager");
            if (folder == null) folder = tree;
            String status = readDocument(folder, "status.txt");
            String log = readDocument(folder, "bot.log");
            if (!status.isEmpty()) showStatus(status.trim());
            logView.setText(log.isEmpty() ? "Журнал пока пуст. Запусти бота или проверь состояние." : tail(log, 12000));
        } catch (Exception e) {
            showStatus("Не удалось прочитать папку. Выбери её заново: " + e.getMessage());
        }
    }

    private String readDocument(DocumentFile folder, String name) throws Exception {
        if (folder == null) return "";
        DocumentFile file = folder.findFile(name);
        if (file == null || !file.isFile()) return "";
        try (InputStream in = getContentResolver().openInputStream(file.getUri());
             BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            StringBuilder out = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) out.append(line).append('\n');
            return out.toString();
        }
    }

    private void shareLog() {
        String log = logView.getText().toString();
        if (log.isEmpty() || log.startsWith("Журнал") || log.startsWith("Сначала")) {
            Toast.makeText(this, "Сначала обнови журнал", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent share = new Intent(Intent.ACTION_SEND);
        share.setType("text/plain");
        share.putExtra(Intent.EXTRA_SUBJECT, "Журнал работы Сказа");
        share.putExtra(Intent.EXTRA_TEXT, tail(log, 12000));
        startActivity(Intent.createChooser(share, "Отправить журнал"));
    }

    private boolean isPackageInstalled(String packageName) {
        try {
            getPackageManager().getPackageInfo(packageName, PackageManager.GET_ACTIVITIES);
            return true;
        } catch (PackageManager.NameNotFoundException e) {
            return false;
        }
    }

    private void showStatus(String text) {
        if (statusView != null) statusView.setText(text);
    }

    private String tail(String value, int max) {
        return value.length() <= max ? value : value.substring(value.length() - max);
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
