package com.skaz.manager;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;
import com.chaquo.python.PyException;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

public class BotRuntimeService extends Service {
    private static final String TAG = "SkazRuntime";
    private static final String CHANNEL_ID = "skaz_bot_runtime";
    private static final int NOTIFICATION_ID = 7001;
    private Thread pythonThread;

    @Override public void onCreate() {
        super.onCreate();
        createNotificationChannel();
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? "start" : intent.getAction();
        if ("stop".equals(action)) {
            stopForeground(true);
            stopSelf();
            return START_NOT_STICKY;
        }
        startForegroundCompat();
        setStatus("Запускается встроенный Python…");
        if (pythonThread != null && pythonThread.isAlive()) return START_STICKY;

        pythonThread = new Thread(this::runPythonBot, "skaz-python-runtime");
        pythonThread.start();
        return START_STICKY;
    }

    private void runPythonBot() {
        try {
            String telegram = CredentialStore.get(this, "telegram_token");
            String openRouter = CredentialStore.get(this, "openrouter_key");
            String model = CredentialStore.get(this, "openrouter_model");
            String githubToken = CredentialStore.get(this, "github_diagnostics_token");
            boolean openRouterEnabled = getSharedPreferences("skaz_runtime", MODE_PRIVATE)
                    .getBoolean("openrouter_enabled", true);
            if (telegram == null || telegram.trim().isEmpty()) {
                setStatus("Не задан Telegram Bot Token. Открой настройки приложения.");
                stopSelf();
                return;
            }
            File root = new File(getFilesDir(), "skaz");
            File lore = new File(root, "lore");
            if (!lore.exists() && !lore.mkdirs()) throw new IllegalStateException("Не удалось создать папку lore");
            copyAssetTree("lore", lore);
            File creative = new File(root, "creative");
            if (!creative.exists() && !creative.mkdirs()) throw new IllegalStateException("Не удалось создать папку creative");
            copyAssetTree("creative", creative);

            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            setStatus(!openRouterEnabled
                    ? "Python загружен. Режим локальной Qwen3 — OpenRouter отключён."
                    : (openRouter == null || openRouter.trim().isEmpty()
                        ? "Python загружен. Запускаю Сказа без внешнего ИИ…"
                        : "Python загружен. Сказ подключается к Telegram…"));
            String localModelPath = "";
            try {
                if (LocalModelManager.isReady(this)) {
                    localModelPath = LocalModelManager.modelFile(this).getAbsolutePath();
                }
            } catch (Exception ignored) {
                // The deterministic offline core remains available without the model.
            }
            Python.getInstance().getModule("android_entry").callAttr(
                    "run_bot", telegram, openRouter,
                    model == null ? "openrouter/free" : model,
                    root.getAbsolutePath(), lore.getAbsolutePath(), githubToken, localModelPath, openRouterEnabled);
            setStatus("Сказ остановлен.");
            stopSelf();
        } catch (PyException e) {
            Log.e(TAG, "Python bot failed", e);
            setStatus("Ошибка Python: " + safeMessage(e));
            stopSelf();
        } catch (Exception e) {
            Log.e(TAG, "Could not start embedded bot", e);
            setStatus("Не удалось запустить Сказ: " + safeMessage(e));
        }
    }

    private void copyAssetTree(String assetPath, File destination) throws Exception {
        String[] children = getAssets().list(assetPath);
        if (children == null || children.length == 0) {
            File parent = destination.getParentFile();
            if (parent != null && !parent.exists()) parent.mkdirs();
            try (InputStream in = getAssets().open(assetPath);
                 FileOutputStream out = new FileOutputStream(destination)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            }
            return;
        }
        if (!destination.exists() && !destination.mkdirs()) {
            throw new IllegalStateException("Не удалось создать " + destination);
        }
        for (String child : children) {
            copyAssetTree(assetPath + "/" + child, new File(destination, child));
        }
    }

    private void startForegroundCompat() {
        Intent open = new Intent(this, MainActivity.class);
        PendingIntent pending = PendingIntent.getActivity(this, 0, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        Notification notification = builder
                .setContentTitle("Сказ живёт")
                .setContentText("Бот работает в автономном режиме")
                .setSmallIcon(android.R.drawable.stat_notify_chat)
                .setContentIntent(pending)
                .setOngoing(true)
                .build();
        startForeground(NOTIFICATION_ID, notification);
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL_ID,
                    "Работа Сказа", NotificationManager.IMPORTANCE_LOW);
            channel.setDescription("Показывает, когда Сказ работает в фоне");
            NotificationManager manager = getSystemService(NotificationManager.class);
            if (manager != null) manager.createNotificationChannel(channel);
        }
    }

    private void setStatus(String value) {
        getSharedPreferences("skaz_runtime", MODE_PRIVATE).edit().putString("status", value).apply();
        try {
            File directory = new File(getFilesDir(), "skaz");
            if (!directory.exists()) directory.mkdirs();
            try (FileOutputStream output = new FileOutputStream(new File(directory, "status.txt"), false)) {
                output.write((value + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            }
        } catch (Exception error) {
            Log.w(TAG, "Could not persist runtime status: " + error.getClass().getSimpleName());
        }
    }

    private String safeMessage(Exception error) {
        String message = error.getMessage();
        if (message == null) return error.getClass().getSimpleName();
        // Never echo credentials if a third-party exception includes request URLs.
        return message.replaceAll("(?i)(bot)[0-9]{5,}:[A-Za-z0-9_-]+", "$1[скрыто]")
                .replaceAll("(?i)Bearer\\s+\\S+", "Bearer [скрыто]");
    }

    @Override public void onDestroy() {
        super.onDestroy();
        // The runtime runs in its own :bot process. Ending that process is the
        // reliable way to stop a blocking python-telegram-bot polling loop.
        android.os.Process.killProcess(android.os.Process.myPid());
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
