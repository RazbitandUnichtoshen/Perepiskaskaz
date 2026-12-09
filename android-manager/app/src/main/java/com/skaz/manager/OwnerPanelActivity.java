package com.skaz.manager;

import android.app.Activity;
import android.app.DatePickerDialog;
import android.app.TimePickerDialog;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.content.res.ColorStateList;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Locale;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.UUID;

/** Owner-only local control surface. Requests are processed by the Python bot process. */
public class OwnerPanelActivity extends Activity {
    private static final String OWNER_TELEGRAM_ID = "270083159";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ArrayList<Recipient> recipientItems = new ArrayList<>();
    private Spinner recipientSpinner;
    private ArrayAdapter<Recipient> recipientAdapter;
    private RadioGroup actionGroup;
    private EditText intentionField;
    private EditText eventAtField;
    private EditText eventLocationField;
    private EditText deliverAtField;
    private TextView calendarView;
    private TextView statusView;
    private TextView healthView;
    private TextView previewView;
    private TextView historyView;
    private Button draftButton;
    private Button approveButton;
    private Button cancelButton;
    private String currentDraftId = "";
    private String renderedDraftId = "";
    private String lastLoggedStateTimestamp = "";
    private String lastLoggedStateError = "";
    private boolean stateMissingLogged;
    private long lastStateDiagnosticAt;
    private final Runnable refresh = new Runnable() {
        @Override public void run() {
            readState();
            handler.postDelayed(this, 1500);
        }
    };

    private static final class Recipient {
        final long chatId;
        final String name;
        final boolean isOwner;
        Recipient(long chatId, String name, boolean isOwner) {
            this.chatId = chatId;
            this.name = name;
            this.isOwner = isOwner;
        }
        @Override public String toString() { return name; }
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFF11151B);
        getWindow().setNavigationBarColor(0xFF11151B);
        buildUi();
        recordPanelEvent("activity_opened", "on_create", "ok", "", -1, -1);
        readState();
    }

    @Override protected void onResume() {
        super.onResume();
        handler.removeCallbacks(refresh);
        handler.post(refresh);
    }

    @Override protected void onPause() {
        handler.removeCallbacks(refresh);
        super.onPause();
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(18), dp(18), dp(18), dp(22));
        root.setBackgroundColor(0xFF11151B);

        TextView title = new TextView(this);
        title.setText("ПАНЕЛЬ ВЛАДЕЛЬЦА");
        title.setTextColor(0xFFF0E6D2);
        title.setTextSize(23);
        title.setLetterSpacing(0.06f);
        root.addView(title, matchWrap());

        TextView subtitle = new TextView(this);
        subtitle.setText("Поручение остаётся твоим. Слова подбирает Сказ.");
        subtitle.setTextColor(0xFF9BA7B4);
        subtitle.setTextSize(13);
        subtitle.setPadding(0, dp(5), 0, dp(14));
        root.addView(subtitle, matchWrap());

        statusView = text("Связываюсь с ядром Сказа…", 0xFFFFD78A, 13);
        statusView.setPadding(dp(13), dp(12), dp(13), dp(12));
        statusView.setBackgroundColor(0xFF202833);
        root.addView(statusView, matchWrap());

        section(root, "СОСТОЯНИЕ ЯДРА");
        healthView = text("Снимок ещё не запрашивали.", 0xFF9BA7B4, 12);
        healthView.setPadding(dp(12), dp(10), dp(12), dp(10));
        healthView.setBackgroundColor(0xFF1A2029);
        root.addView(healthView, matchWrap());
        root.addView(button("ПРОВЕРИТЬ СОСТОЯНИЕ", v -> requestHealthCheck()), buttonParams());

        section(root, "КОМУ ОБРАТИТЬСЯ");
        recipientSpinner = new Spinner(this);
        recipientAdapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, recipientItems);
        recipientAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        recipientSpinner.setAdapter(recipientAdapter);
        root.addView(recipientSpinner, matchWrap());

        section(root, "ЧТО НУЖНО СКАЗУ");
        actionGroup = new RadioGroup(this);
        actionGroup.setOrientation(RadioGroup.VERTICAL);
        addRadio("Пусть Сказ сам напишет", "message", true);
        addRadio("Передать мою мысль для ответа", "reply", false);
        addRadio("Приглашение или сюжетное событие", "event", false);
        root.addView(actionGroup, matchWrap());

        section(root, "ТВОЁ НАМЕРЕНИЕ");
        intentionField = new EditText(this);
        intentionField.setTextColor(0xFFF0E6D2);
        intentionField.setHintTextColor(0xFF8995A3);
        intentionField.setHint("Опиши смысл, а не готовую реплику. Сказ сам подберёт слова…");
        intentionField.setTextSize(14);
        intentionField.setGravity(Gravity.TOP | Gravity.START);
        intentionField.setMinLines(3);
        intentionField.setMaxLines(6);
        intentionField.setPadding(dp(12), dp(10), dp(12), dp(10));
        intentionField.setBackgroundTintList(ColorStateList.valueOf(0xFF8995A3));
        root.addView(intentionField, matchWrap());

        section(root, "ДАТА И МЕСТО СОБЫТИЯ (ТОЛЬКО ДЛЯ СЮЖЕТНОГО СОБЫТИЯ)");
        eventAtField = editField("Дата и время события в часовом поясе телефона");
        root.addView(eventAtField, matchWrap());
        root.addView(button("ВЫБРАТЬ ДАТУ И ВРЕМЯ СОБЫТИЯ", v -> pickDateTime(eventAtField)), buttonParams());
        eventLocationField = editField("Например: таверна «Пинта», Кагалот");
        root.addView(eventLocationField, matchWrap());

        section(root, "ОТЛОЖЕННАЯ ОТПРАВКА (НЕОБЯЗАТЕЛЬНО)");
        deliverAtField = editField("Оставь пустым для немедленной отправки");
        root.addView(deliverAtField, matchWrap());
        root.addView(button("ВЫБРАТЬ ВРЕМЯ ОТПРАВКИ", v -> pickDateTime(deliverAtField)), buttonParams());

        draftButton = button("СОСТАВИТЬ ЧЕРНОВИК", v -> requestDraft());
        draftButton.setEnabled(false);
        root.addView(draftButton, buttonParams());

        section(root, "ЧЕРНОВИК ОТ СКАЗА");
        previewView = text("Здесь появится текст. Ничего не отправится без твоего подтверждения.", 0xFFE0E5EA, 14);
        previewView.setPadding(dp(13), dp(13), dp(13), dp(13));
        previewView.setBackgroundColor(0xFF1A2029);
        previewView.setTextIsSelectable(true);
        root.addView(previewView, matchWrap());

        approveButton = button("ПОДТВЕРДИТЬ И ОТПРАВИТЬ", v -> approveDraft());
        approveButton.setEnabled(false);
        root.addView(approveButton, buttonParams());

        cancelButton = button("ОТМЕНИТЬ ЧЕРНОВИК / ОТЛОЖЕННУЮ ОТПРАВКУ", v -> cancelDraft());
        cancelButton.setEnabled(false);
        root.addView(cancelButton, buttonParams());

        section(root, "КАЛЕНДАРЬ СОБЫТИЙ");
        calendarView = text("Запланированных событий пока нет.", 0xFF9BA7B4, 12);
        calendarView.setPadding(dp(12), dp(10), dp(12), dp(10));
        calendarView.setBackgroundColor(0xFF1A2029);
        root.addView(calendarView, matchWrap());

        section(root, "ПОСЛЕДНИЕ ДЕЙСТВИЯ");
        historyView = text("История появится после первого действия.", 0xFF9BA7B4, 12);
        historyView.setPadding(dp(12), dp(10), dp(12), dp(10));
        historyView.setBackgroundColor(0xFF1A2029);
        root.addView(historyView, matchWrap());

        TextView note = text(
                "Список содержит только личные чаты, которые уже открыты собеседником и в которых разрешены инициативные сообщения. Группы и закрытые личные чаты недоступны. Каждая отправка требует отдельного подтверждения.",
                0xFF8995A3, 11);
        note.setPadding(0, dp(14), 0, 0);
        root.addView(note, matchWrap());

        Button back = button("НАЗАД К ОСНОВНОМУ ПУЛЬТУ", v -> finish());
        root.addView(back, buttonParams());

        ScrollView page = new ScrollView(this);
        page.setFillViewport(true);
        page.addView(root);
        setContentView(page);
    }

    private void addRadio(String label, String value, boolean checked) {
        RadioButton radio = new RadioButton(this);
        radio.setText(label);
        radio.setId(View.generateViewId());
        radio.setTag(value);
        radio.setTextColor(0xFFD3D9E0);
        radio.setTextSize(13);
        radio.setChecked(checked);
        actionGroup.addView(radio, matchWrap());
    }

    private String selectedActionType() {
        int selected = actionGroup.getCheckedRadioButtonId();
        View view = actionGroup.findViewById(selected);
        if (view instanceof RadioButton && view.getTag() != null) return String.valueOf(view.getTag());
        return "message";
    }

    private void requestHealthCheck() {
        JSONObject request = new JSONObject();
        try {
            request.put("type", "health");
            request.put("owner_id", OWNER_TELEGRAM_ID);
            enqueue(request);
            statusView.setText("Проверяю ядро, базу и служебные сигналы…");
        } catch (Exception error) {
            recordPanelEvent("health_request_enqueue_failed", "health", "error", error.getClass().getSimpleName(), -1, -1);
            statusView.setText("Не удалось запросить диагностику.");
        }
    }

    private void requestDraft() {
        if (recipientItems.isEmpty() || recipientSpinner.getSelectedItemPosition() < 0) {
            statusView.setText("Пока нет доступных личных собеседников. Проверь, что Сказ запущен и нужный человек уже нажал Start.");
            return;
        }
        String intention = intentionField.getText().toString().trim();
        if (intention.isEmpty()) {
            statusView.setText("Сначала напиши, что именно ты хочешь поручить Сказу.");
            return;
        }
        Recipient recipient = recipientItems.get(recipientSpinner.getSelectedItemPosition());
        if (recipient.isOwner) {
            statusView.setText("Это ваш собственный чат. Вы отображаетесь здесь для проверки списка, но поручение нужно адресовать другому собеседнику.");
            return;
        }
        JSONObject request = new JSONObject();
        try {
            request.put("type", "draft");
            request.put("owner_id", OWNER_TELEGRAM_ID);
            request.put("action_id", UUID.randomUUID().toString());
            request.put("target_chat_id", recipient.chatId);
            request.put("action_type", selectedActionType());
            request.put("intention", intention);
            request.put("event_at", eventAtField.getText().toString().trim());
            request.put("event_location", eventLocationField.getText().toString().trim());
            request.put("deliver_at", deliverAtField.getText().toString().trim());
            enqueue(request);
            currentDraftId = "";
            renderedDraftId = "";
            approveButton.setEnabled(false);
            cancelButton.setEnabled(false);
            previewView.setText("Сказ обдумывает поручение и подбирает слова…");
            statusView.setText("Запрос передан Сказу. Жду черновик.");
            draftButton.setEnabled(false);
            handler.postDelayed(() -> draftButton.setEnabled(true), 5000);
        } catch (Exception error) {
            recordPanelEvent("request_enqueue_failed", "draft", "error", error.getClass().getSimpleName(), -1, -1);
            statusView.setText("Не удалось передать поручение: " + error.getClass().getSimpleName());
        }
    }

    private void approveDraft() {
        if (currentDraftId.isEmpty()) return;
        JSONObject request = new JSONObject();
        try {
            request.put("type", "approve");
            request.put("owner_id", OWNER_TELEGRAM_ID);
            request.put("action_id", currentDraftId);
            enqueue(request);
            approveButton.setEnabled(false);
            cancelButton.setEnabled(false);
            statusView.setText("Подтверждение принято. Сказ отправляет сообщение…");
        } catch (Exception error) {
            statusView.setText("Не удалось подтвердить отправку.");
        }
    }

    private void cancelDraft() {
        if (currentDraftId.isEmpty()) return;
        JSONObject request = new JSONObject();
        try {
            request.put("type", "cancel");
            request.put("owner_id", OWNER_TELEGRAM_ID);
            request.put("action_id", currentDraftId);
            enqueue(request);
            approveButton.setEnabled(false);
            cancelButton.setEnabled(false);
            statusView.setText("Отмена передана Сказу.");
        } catch (Exception error) {
            statusView.setText("Не удалось отменить черновик.");
        }
    }

    private void enqueue(JSONObject request) throws Exception {
        File root = new File(getFilesDir(), "skaz/owner_panel/inbox");
        if (!root.exists() && !root.mkdirs()) throw new IllegalStateException("Не удалось создать очередь");
        String id = UUID.randomUUID().toString();
        File temporary = new File(root, id + ".tmp");
        File destination = new File(root, id + ".json");
        try (FileOutputStream output = new FileOutputStream(temporary)) {
            output.write(request.toString().getBytes(StandardCharsets.UTF_8));
            output.getFD().sync();
        }
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IllegalStateException("Не удалось передать запрос ядру");
        }
        recordPanelEvent("request_queued", request.optString("type", "unknown"),
                "ok", "", -1, -1);
    }

    private void readState() {
        long readStarted = System.currentTimeMillis();
        File state = new File(getFilesDir(), "skaz/owner_panel/state.json");
        if (!state.isFile()) {
            if (!stateMissingLogged) {
                recordPanelEvent("state_missing", "read_state", "waiting", "", -1, -1);
                stateMissingLogged = true;
            }
            statusView.setText("Панель ждёт запущенное ядро Сказа. Вернись на главный экран и запусти его.");
            return;
        }
        stateMissingLogged = false;
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            try (FileInputStream input = new FileInputStream(state)) {
                byte[] buffer = new byte[4096];
                int count;
                while ((count = input.read(buffer)) != -1) bytes.write(buffer, 0, count);
            }
            String raw = new String(bytes.toByteArray(), StandardCharsets.UTF_8);
            JSONObject data = new JSONObject(raw);
            String stateTimestamp = data.optString("updated_at", "");
            long stateAgeSeconds = stateAgeSeconds(stateTimestamp);
            long diagnosticNow = System.currentTimeMillis();
            if (stateAgeSeconds > 20) {
                statusView.setText("Нет свежего сигнала от ядра панели: состояние устарело на " + stateAgeSeconds + " сек.");
                if (!stateTimestamp.equals(lastLoggedStateTimestamp) || diagnosticNow - lastStateDiagnosticAt > 60000) {
                    recordPanelEvent("state_stale", "read_state", "warning", "", -1, stateAgeSeconds * 1000);
                    lastLoggedStateTimestamp = stateTimestamp;
                    lastStateDiagnosticAt = diagnosticNow;
                }
            } else if (diagnosticNow - lastStateDiagnosticAt > 60000) {
                recordPanelEvent("state_read", "read_state", "ok", "", data.optJSONArray("recipients") == null ? 0 : data.optJSONArray("recipients").length(),
                        System.currentTimeMillis() - readStarted);
                lastLoggedStateTimestamp = stateTimestamp;
                lastStateDiagnosticAt = diagnosticNow;
            }
            JSONArray recipients = data.optJSONArray("recipients");
            updateRecipients(recipients == null ? new JSONArray() : recipients);
            JSONArray actions = data.optJSONArray("actions");
            updateActions(actions == null ? new JSONArray() : actions);
            JSONArray events = data.optJSONArray("events");
            updateCalendar(events == null ? new JSONArray() : events);
            JSONObject result = data.optJSONObject("last_result");
            String message = result == null ? "" : result.optString("message", "");
            if (stateAgeSeconds <= 20) {
                if (!message.isEmpty()) statusView.setText(message);
                else statusView.setText("Связь с ядром есть. Доступных личных собеседников: " + recipientItems.size() + ".");
            }
            JSONObject health = data.optJSONObject("health");
            if (health != null && !"ok".equals(health.optString("database", "ok"))) {
                recordPanelEvent("backend_health_warning", "read_state", "warning", "", -1, -1);
            }
            renderHealthSnapshot(data.optJSONObject("health_snapshot"));
        } catch (Exception error) {
            String type = error.getClass().getSimpleName();
            if (!type.equals(lastLoggedStateError) || System.currentTimeMillis() - lastStateDiagnosticAt > 60000) {
                recordPanelEvent("state_read_failed", "read_state", "error", type, -1, System.currentTimeMillis() - readStarted);
                lastLoggedStateError = type;
                lastStateDiagnosticAt = System.currentTimeMillis();
            }
            statusView.setText("Не удалось прочитать состояние панели: " + type);
        }
    }

    private void renderHealthSnapshot(JSONObject snapshot) {
        if (snapshot == null || snapshot.length() == 0) return;
        JSONObject database = snapshot.optJSONObject("database");
        JSONObject runtime = snapshot.optJSONObject("runtime");
        JSONObject statuses = snapshot.optJSONObject("status_files");
        JSONObject ownerStatus = statuses == null ? null : statuses.optJSONObject("owner_panel");
        JSONObject diagnostic = snapshot.optJSONObject("diagnostics");
        boolean databaseOk = database != null && database.optBoolean("exists")
                && database.optBoolean("readable") && database.optBoolean("quick_check_ok")
                && database.optBoolean("integrity_check_ok");
        StringBuilder report = new StringBuilder();
        report.append("База данных: ").append(databaseOk ? "исправна" : "есть проблема/не проверена");
        if (database != null) report.append(" · ").append(database.optLong("size_bytes", 0) / 1024).append(" КБ");
        if (runtime != null) {
            report.append("\\nAI очередь: ").append(runtime.optBoolean("request_lock_locked") ? "занята" : "свободна");
            report.append(" · локальная модель: ").append(runtime.optBoolean("local_model_lock_locked") ? "занята" : "свободна");
            report.append(" · квотных уведомлений: ").append(runtime.optInt("quota_notice_count", 0));
        }
        if (ownerStatus != null) {
            report.append("\\nПанель: ").append(ownerStatus.optBoolean("exists") ? "файл состояния есть" : "файл состояния отсутствует");
            if (ownerStatus.has("age_seconds")) report.append(" · возраст ").append(ownerStatus.optLong("age_seconds")).append(" сек.");
        }
        if (diagnostic != null) {
            report.append("\\nСобытий в журнале: ").append(diagnostic.optInt("event_count", 0));
            String latest = diagnostic.optString("latest_event", "");
            if (!latest.isEmpty()) report.append(" · последнее: ").append(latest);
        }
        healthView.setText(report.toString());
        if (!databaseOk) recordPanelEvent("backend_health_warning", "health_snapshot", "warning", "", -1, -1);
    }

    private long stateAgeSeconds(String timestamp) {
        if (timestamp == null || timestamp.trim().isEmpty()) return Long.MAX_VALUE;
        try {
            String normalized = timestamp.replaceAll("(\\.\\d{3})\\d+(?=[+-]\\d{2}:\\d{2}$)", "$1");
            SimpleDateFormat parser = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSXXX", Locale.US);
            Date parsed = parser.parse(normalized);
            if (parsed == null) return Long.MAX_VALUE;
            return Math.max(0L, (System.currentTimeMillis() - parsed.getTime()) / 1000L);
        } catch (Exception ignored) {
            try {
                SimpleDateFormat parser = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US);
                Date parsed = parser.parse(timestamp);
                if (parsed == null) return Long.MAX_VALUE;
                return Math.max(0L, (System.currentTimeMillis() - parsed.getTime()) / 1000L);
            } catch (Exception alsoIgnored) {
                return Long.MAX_VALUE;
            }
        }
    }

    private void recordPanelEvent(String event, String operation, String status, String errorType, int count, long elapsedMs) {
        try {
            File directory = new File(getFilesDir(), "skaz/owner_panel");
            if (!directory.exists() && !directory.mkdirs()) return;
            File target = new File(directory, "android-diagnostics.jsonl");
            if (target.exists() && target.length() > 256 * 1024) {
                File backup = new File(directory, "android-diagnostics.jsonl.1");
                if (backup.exists()) backup.delete();
                target.renameTo(backup);
            }
            JSONObject item = new JSONObject();
            SimpleDateFormat stamp = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
            stamp.setTimeZone(java.util.TimeZone.getTimeZone("UTC"));
            item.put("timestamp", stamp.format(new Date()));
            item.put("event", "owner_panel_android_" + event);
            item.put("component", "android_panel");
            item.put("operation", operation == null ? "" : operation);
            item.put("status", status == null ? "" : status);
            if (errorType != null && !errorType.isEmpty()) item.put("error_type", errorType);
            if (count >= 0) item.put("count", count);
            if (elapsedMs >= 0) item.put("age_ms", elapsedMs);
            try (FileOutputStream output = new FileOutputStream(target, true)) {
                output.write((item.toString() + "\n").getBytes(StandardCharsets.UTF_8));
                output.getFD().sync();
            }
            Log.i("SkazOwnerPanel", event + " operation=" + operation + " status=" + status
                    + (errorType == null || errorType.isEmpty() ? "" : " error=" + errorType));
        } catch (Exception error) {
            Log.w("SkazOwnerPanel", "Could not persist panel diagnostic: " + error.getClass().getSimpleName());
        }
    }

    private void updateCalendar(JSONArray events) {
        if (events.length() == 0) {
            calendarView.setText("Запланированных событий пока нет.");
            return;
        }
        StringBuilder text = new StringBuilder();
        for (int i = 0; i < events.length(); i++) {
            JSONObject event = events.optJSONObject(i);
            if (event == null) continue;
            text.append(event.optString("title", "Событие")).append("\n")
                .append(formatEventDate(event.optString("event_at", ""))).append(" · ")
                .append(event.optString("event_location", "")).append("\n")
                .append("Статус: ").append(eventStatusLabel(event.optString("status", "")))
                .append("\n\n");
        }
        calendarView.setText(text.toString().trim());
    }

    private String eventStatusLabel(String status) {
        switch (status) {
            case "planned": return "запланировано";
            case "invitation_sent": return "приглашение отправлено";
            case "due": return "дата наступила; встреча не подтверждена";
            default: return status;
        }
    }

    private void updateRecipients(JSONArray source) throws Exception {
        long selectedId = recipientSpinner.getSelectedItem() instanceof Recipient
                ? ((Recipient) recipientSpinner.getSelectedItem()).chatId : -1;
        ArrayList<Recipient> fresh = new ArrayList<>();
        for (int i = 0; i < source.length(); i++) {
            JSONObject item = source.optJSONObject(i);
            if (item == null || !item.optBoolean("private_chat_open", false)) continue;
            long id = item.optLong("chat_id", -1);
            String name = item.optString("name", "Собеседник");
            boolean isOwner = item.optBoolean("is_owner", false);
            if (id > 0) fresh.add(new Recipient(id, name, isOwner));
        }
        boolean changed = fresh.size() != recipientItems.size();
        if (!changed) {
            for (int i = 0; i < fresh.size(); i++) {
                if (fresh.get(i).chatId != recipientItems.get(i).chatId
                        || !fresh.get(i).name.equals(recipientItems.get(i).name)) { changed = true; break; }
            }
        }
        if (!changed) return;
        recipientItems.clear();
        recipientItems.addAll(fresh);
        recordPanelEvent("recipient_list_changed", "update_recipients", "ok", "", fresh.size(), -1);
        recipientAdapter.notifyDataSetChanged();
        for (int i = 0; i < recipientItems.size(); i++) {
            if (recipientItems.get(i).chatId == selectedId) {
                recipientSpinner.setSelection(i);
                break;
            }
        }
        draftButton.setEnabled(!recipientItems.isEmpty());
    }

    private void updateActions(JSONArray actions) {
        StringBuilder history = new StringBuilder();
        String readyId = "";
        String readyText = "";
        String readyStatus = "";
        for (int i = 0; i < actions.length(); i++) {
            JSONObject item = actions.optJSONObject(i);
            if (item == null) continue;
            String id = item.optString("action_id", "");
            String status = item.optString("status", "");
            if (readyId.isEmpty() && ("draft_ready".equals(status) || "scheduled".equals(status))) {
                readyId = id;
                readyText = item.optString("draft_text", "");
                readyStatus = status;
            }
            history.append(statusLabel(status)).append(" · ")
                    .append(item.optString("created_at", ""));
            if ("scheduled".equals(status) && !item.optString("deliver_at", "").isEmpty()) {
                history.append(" · доставка: ").append(formatEventDate(item.optString("deliver_at", "")));
            }
            history.append("\n");
        }
        if (!history.toString().isEmpty()) historyView.setText(history.toString());
        if (!readyId.isEmpty()) {
            currentDraftId = readyId;
            if (!readyId.equals(renderedDraftId)) {
                previewView.setText(readyText);
                renderedDraftId = readyId;
            }
            approveButton.setEnabled("draft_ready".equals(readyStatus));
            cancelButton.setEnabled(true);
        } else if (currentDraftId.isEmpty() || !hasReadyDraft(actions, currentDraftId)) {
            if (!currentDraftId.isEmpty()) {
                currentDraftId = "";
                renderedDraftId = "";
                previewView.setText("Черновик обработан. Здесь появится следующий.");
            }
            approveButton.setEnabled(false);
            cancelButton.setEnabled(false);
        }
    }

    private boolean hasReadyDraft(JSONArray actions, String id) {
        for (int i = 0; i < actions.length(); i++) {
            JSONObject item = actions.optJSONObject(i);
            if (item != null && id.equals(item.optString("action_id"))
                    && ("draft_ready".equals(item.optString("status"))
                    || "scheduled".equals(item.optString("status")))) return true;
        }
        return false;
    }

    private String statusLabel(String status) {
        switch (status) {
            case "generating": return "Черновик готовится";
            case "draft_ready": return "Ожидает подтверждения";
            case "sending": return "Отправляется";
            case "scheduled": return "Ожидает назначенного времени";
            case "sent": return "Отправлено";
            case "cancelled": return "Отменено";
            case "failed": return "Ошибка";
            default: return status;
        }
    }

    private void section(LinearLayout root, String value) {
        TextView label = text(value, 0xFFD8C7A1, 12);
        label.setPadding(0, dp(17), 0, dp(6));
        root.addView(label, matchWrap());
    }

    private String formatEventDate(String raw) {
        try {
            SimpleDateFormat parser = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US);
            Date date = parser.parse(raw);
            if (date == null) return raw;
            return new SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault()).format(date);
        } catch (Exception ignored) {
            return raw;
        }
    }

    private void pickDateTime(EditText field) {
        Calendar selected = Calendar.getInstance();
        selected.add(Calendar.DAY_OF_YEAR, 1);
        selected.set(Calendar.HOUR_OF_DAY, 18);
        selected.set(Calendar.MINUTE, 0);
        selected.set(Calendar.SECOND, 0);
        selected.set(Calendar.MILLISECOND, 0);
        DatePickerDialog dateDialog = new DatePickerDialog(this, (picker, year, month, day) -> {
            selected.set(Calendar.YEAR, year);
            selected.set(Calendar.MONTH, month);
            selected.set(Calendar.DAY_OF_MONTH, day);
            TimePickerDialog timeDialog = new TimePickerDialog(this, (timePicker, hour, minute) -> {
                selected.set(Calendar.HOUR_OF_DAY, hour);
                selected.set(Calendar.MINUTE, minute);
                selected.set(Calendar.SECOND, 0);
                SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US);
                field.setText(format.format(selected.getTime()));
            }, selected.get(Calendar.HOUR_OF_DAY), selected.get(Calendar.MINUTE), true);
            timeDialog.show();
        }, selected.get(Calendar.YEAR), selected.get(Calendar.MONTH), selected.get(Calendar.DAY_OF_MONTH));
        dateDialog.getDatePicker().setMinDate(System.currentTimeMillis() + 120000L);
        dateDialog.show();
    }

    private EditText editField(String hint) {
        EditText field = new EditText(this);
        field.setTextColor(0xFFF0E6D2);
        field.setHintTextColor(0xFF8995A3);
        field.setHint(hint);
        field.setTextSize(13);
        field.setSingleLine(true);
        field.setPadding(dp(12), dp(9), dp(12), dp(9));
        field.setBackgroundTintList(ColorStateList.valueOf(0xFF8995A3));
        return field;
    }

    private TextView text(String value, int color, int size) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextColor(color);
        view.setTextSize(size);
        return view;
    }

    private Button button(String label, View.OnClickListener listener) {
        Button view = new Button(this);
        view.setText(label);
        view.setTextSize(12);
        view.setTextColor(0xFFF0E6D2);
        view.setAllCaps(false);
        view.setBackgroundTintList(ColorStateList.valueOf(0xFF344354));
        view.setOnClickListener(listener);
        return view;
    }

    private LinearLayout.LayoutParams buttonParams() {
        LinearLayout.LayoutParams params = matchWrap();
        params.topMargin = dp(7);
        return params;
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(-1, -2);
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
