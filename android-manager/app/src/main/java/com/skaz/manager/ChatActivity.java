package com.skaz.manager;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.content.Context;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.util.UUID;

/** Owner's local conversation with Skaz. Messages never pass through Telegram. */
public class ChatActivity extends Activity {
    private static final String OWNER_ID = "270083159";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private File chatRoot;
    private File inbox;
    private File responses;
    private File historyFile;
    private LinearLayout transcript;
    private ScrollView scroll;
    private EditText composer;
    private Button sendButton;
    private TextView statusView;
    private String pendingId = "";
    private String renderedHistory = "";
    private boolean runtimeReady;
    private boolean runtimeConfigured;
    private final Runnable poll = new Runnable() {
        @Override public void run() {
            refreshRuntimeStatus();
            refreshHistory();
            checkResponse();
            handler.postDelayed(this, 700);
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFF11151B);
        getWindow().setNavigationBarColor(0xFF11151B);
        setupPaths();
        buildUi();
        pendingId = getPreferences(MODE_PRIVATE).getString("pendingChatId", "");
        refreshHistory();
        startRuntimeIfConfigured();
        if (!pendingId.isEmpty()) {
            sendButton.setEnabled(false);
            sendButton.setText("ЖДУ…");
        }
    }

    @Override protected void onResume() {
        super.onResume();
        handler.removeCallbacks(poll);
        handler.post(poll);
    }

    @Override protected void onPause() {
        handler.removeCallbacks(poll);
        super.onPause();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacks(poll);
        super.onDestroy();
    }

    private void setupPaths() {
        chatRoot = new File(new File(getFilesDir(), "skaz"), "android_chat");
        inbox = new File(chatRoot, "inbox");
        responses = new File(chatRoot, "responses");
        historyFile = new File(chatRoot, "history.json");
        inbox.mkdirs();
        responses.mkdirs();
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(14), dp(12), dp(14), dp(12));
        root.setBackgroundColor(0xFF11151B);

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("СКАЗ");
        title.setTextColor(0xFFF0E6D2);
        title.setTextSize(23);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        header.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        Button back = button("НАЗАД");
        back.setOnClickListener(v -> finish());
        header.addView(back, new LinearLayout.LayoutParams(-2, -2));
        root.addView(header, matchWrap());

        statusView = text("Подключаю личный канал…", 0xFFFFD78A, 12);
        statusView.setPadding(dp(10), dp(9), dp(10), dp(9));
        statusView.setBackgroundColor(0xFF202833);
        LinearLayout.LayoutParams statusParams = matchWrap();
        statusParams.topMargin = dp(8);
        root.addView(statusView, statusParams);

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        transcript = new LinearLayout(this);
        transcript.setOrientation(LinearLayout.VERTICAL);
        transcript.setPadding(dp(2), dp(12), dp(2), dp(12));
        scroll.addView(transcript, new ScrollView.LayoutParams(-1, -2));
        LinearLayout.LayoutParams scrollParams = new LinearLayout.LayoutParams(-1, 0, 1);
        scrollParams.topMargin = dp(8);
        root.addView(scroll, scrollParams);

        LinearLayout composerRow = new LinearLayout(this);
        composerRow.setOrientation(LinearLayout.HORIZONTAL);
        composerRow.setGravity(Gravity.BOTTOM);
        composer = new EditText(this);
        composer.setTextColor(0xFFF0E6D2);
        composer.setHintTextColor(0xFF8995A3);
        composer.setHint("Напиши Сказу…");
        composer.setTextSize(15);
        composer.setMinLines(1);
        composer.setMaxLines(5);
        composer.setGravity(Gravity.TOP | Gravity.START);
        composer.setPadding(dp(12), dp(10), dp(12), dp(10));
        composer.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF8995A3));
        composerRow.addView(composer, new LinearLayout.LayoutParams(0, -2, 1));
        sendButton = button("ОТПРАВИТЬ");
        LinearLayout.LayoutParams sendParams = new LinearLayout.LayoutParams(-2, dp(48));
        sendParams.leftMargin = dp(8);
        composerRow.addView(sendButton, sendParams);
        sendButton.setOnClickListener(v -> sendMessage());
        root.addView(composerRow, matchWrap());

        TextView foot = text("Переписка хранится локально в памяти приложения. Сообщения из этого окна не отправляются в Telegram.", 0xFF8995A3, 10);
        foot.setPadding(dp(2), dp(7), dp(2), 0);
        root.addView(foot, matchWrap());
        setContentView(root);
    }

    private void startRuntimeIfConfigured() {
        try {
            String token = CredentialStore.get(this, "telegram_token");
            if (token == null || token.trim().isEmpty()) {
                runtimeConfigured = false;
                runtimeReady = false;
                composer.setEnabled(false);
                sendButton.setEnabled(false);
                statusView.setText("Сначала укажи Telegram Bot Token в настройках приложения. OpenRouter необязателен.");
                return;
            }
            runtimeConfigured = true;
            composer.setEnabled(false);
            sendButton.setEnabled(false);
            Intent service = new Intent(this, BotRuntimeService.class);
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(service);
            else startService(service);
            statusView.setText("Запускаю ядро Сказа. Чат откроется после готовности службы.");
        } catch (Exception error) {
            runtimeConfigured = false;
            runtimeReady = false;
            composer.setEnabled(false);
            sendButton.setEnabled(false);
            statusView.setText("Не удалось запустить Сказа: " + error.getClass().getSimpleName());
        }
    }

    private void refreshRuntimeStatus() {
        if (!runtimeConfigured) return;
        File statusFile = new File(new File(getFilesDir(), "skaz"), "status.txt");
        if (!statusFile.isFile()) return;
        try {
            String value = readFile(statusFile).trim();
            boolean ready = value.contains("Сказ подключился к Telegram и готов к работе.");
            if (ready != runtimeReady) {
                runtimeReady = ready;
                composer.setEnabled(ready);
                sendButton.setEnabled(ready && pendingId.isEmpty());
            }
            if (ready) {
                if (pendingId.isEmpty()) statusView.setText("Сказ на связи. Можно говорить.");
            } else if (value.contains("Ошибка") || value.contains("Не удалось") || value.toLowerCase().contains("не задан")) {
                statusView.setText(value);
            } else if (pendingId.isEmpty()) {
                statusView.setText("Подключаю Сказа… " + value);
            }
        } catch (Exception error) {
            runtimeReady = false;
            composer.setEnabled(false);
            sendButton.setEnabled(false);
            statusView.setText("Не удалось прочитать состояние Сказа.");
        }
    }

    private void sendMessage() {
        String message = composer.getText().toString().trim();
        if (message.isEmpty()) return;
        if (!runtimeReady) {
            statusView.setText("Сказ ещё не подключился. Подожди завершения запуска.");
            return;
        }
        if (message.length() > 4000) {
            Toast.makeText(this, "Сообщение длиннее 4000 символов.", Toast.LENGTH_SHORT).show();
            return;
        }
        if (!pendingId.isEmpty()) {
            Toast.makeText(this, "Дождись ответа Сказа.", Toast.LENGTH_SHORT).show();
            return;
        }
        try {
            if (!inbox.exists() && !inbox.mkdirs()) throw new IllegalStateException("Не удалось создать очередь чата");
            String id = UUID.randomUUID().toString();
            JSONObject request = new JSONObject();
            request.put("id", id);
            request.put("owner_id", OWNER_ID);
            request.put("text", message);
            request.put("created_at", System.currentTimeMillis());
            File requestFile = new File(inbox, id + ".json");
            writeAtomic(requestFile, request.toString());
            pendingId = id;
            getPreferences(MODE_PRIVATE).edit().putString("pendingChatId", id).apply();
            composer.setText("");
            sendButton.setEnabled(false);
            sendButton.setText("ЖДУ…");
            statusView.setText("Сказ услышал. Подбирает ответ…");
            hideKeyboard();
            handler.post(poll);
        } catch (Exception error) {
            statusView.setText("Не удалось отправить сообщение в ядро: " + error.getClass().getSimpleName());
        }
    }

    private void checkResponse() {
        if (pendingId.isEmpty()) return;
        File response = new File(responses, pendingId + ".json");
        if (!response.isFile()) return;
        try {
            JSONObject result = new JSONObject(readFile(response));
            String state = result.optString("status", "error");
            if ("ok".equals(state)) {
                statusView.setText("Сказ ответил.");
            } else {
                statusView.setText(result.optString("message", "Сказ пока не смог ответить."));
            }
            response.delete();
            pendingId = "";
            getPreferences(MODE_PRIVATE).edit().remove("pendingChatId").apply();
            sendButton.setEnabled(runtimeReady);
            sendButton.setText("ОТПРАВИТЬ");
            refreshHistory();
        } catch (Exception error) {
            statusView.setText("Ошибка чтения ответа: " + error.getClass().getSimpleName());
        }
    }

    private void refreshHistory() {
        if (historyFile == null || !historyFile.isFile()) return;
        try {
            String raw = readFile(historyFile);
            if (raw.equals(renderedHistory)) return;
            JSONArray items = new JSONArray(raw);
            transcript.removeAllViews();
            for (int i = 0; i < items.length(); i++) {
                JSONObject item = items.optJSONObject(i);
                if (item == null) continue;
                boolean user = "user".equals(item.optString("role"));
                addBubble(item.optString("text"), user);
            }
            renderedHistory = raw;
            scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
            if (!pendingId.isEmpty()) statusView.setText("Сказ готовит ответ…");
        } catch (Exception error) {
            statusView.setText("История пока недоступна: " + error.getClass().getSimpleName());
        }
    }

    private void addBubble(String value, boolean user) {
        TextView bubble = text(value, user ? 0xFFF0E6D2 : 0xFFE0E5EA, 15);
        bubble.setPadding(dp(13), dp(10), dp(13), dp(10));
        bubble.setBackgroundColor(user ? 0xFF344354 : 0xFF202833);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                user ? (int)(getResources().getDisplayMetrics().widthPixels * 0.84f) : -1, -2);
        params.gravity = user ? Gravity.END : Gravity.START;
        params.topMargin = dp(5);
        params.bottomMargin = dp(5);
        transcript.addView(bubble, params);
    }

    private void writeAtomic(File target, String value) throws Exception {
        File temporary = new File(target.getParentFile(), target.getName() + ".tmp");
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(value.getBytes(StandardCharsets.UTF_8));
            output.getFD().sync();
        }
        if (target.exists() && !target.delete()) throw new IllegalStateException("Не удалось заменить запрос");
        if (!temporary.renameTo(target)) throw new IllegalStateException("Не удалось записать запрос");
    }

    private String readFile(File file) throws Exception {
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            return output.toString("UTF-8");
        }
    }

    private void hideKeyboard() {
        try {
            InputMethodManager manager = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
            if (manager != null) manager.hideSoftInputFromWindow(composer.getWindowToken(), 0);
        } catch (Exception ignored) {}
    }

    private Button button(String label) {
        Button result = new Button(this);
        result.setText(label);
        result.setTextSize(11);
        result.setTextColor(0xFFF0E6D2);
        result.setAllCaps(false);
        result.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF344354));
        return result;
    }

    private TextView text(String value, int color, int size) {
        TextView result = new TextView(this);
        result.setText(value);
        result.setTextColor(color);
        result.setTextSize(size);
        return result;
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(-1, -2);
    }

    private int dp(int value) {
        return (int)(value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
