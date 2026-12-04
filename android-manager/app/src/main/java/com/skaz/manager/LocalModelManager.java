package com.skaz.manager;

import android.app.DownloadManager;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import java.io.File;

public final class LocalModelManager {
    public static final String FILE_NAME = "Qwen3-0.6B_dynamic_wi4b32_afp32.litertlm";
    private static final long EXPECTED_BYTES = 344671744L;
    private static final String MODEL_URL =
            "https://huggingface.co/litert-community/Qwen3-0.6B/resolve/f2619f9c7418f43402fbd74a018c507caa33f1c7/Qwen3-0.6B_dynamic_wi4b32_afp32.litertlm?download=true";
    private static final String PREFS = "skaz_local_model";
    private static final String DOWNLOAD_ID = "download_id";

    private LocalModelManager() {}

    public static File modelFile(Context context) {
        File directory = context.getExternalFilesDir("models");
        if (directory == null) throw new IllegalStateException("Внешнее хранилище приложения недоступно");
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IllegalStateException("Не удалось создать папку локальной модели");
        }
        return new File(directory, FILE_NAME);
    }

    public static boolean supportsRuntime() {
        for (String abi : Build.SUPPORTED_ABIS) {
            if ("arm64-v8a".equals(abi) || "x86_64".equals(abi)) return true;
        }
        return false;
    }

    public static boolean isReady(Context context) {
        try {
            File file = modelFile(context);
            return file.isFile() && file.length() == EXPECTED_BYTES;
        } catch (Exception ignored) {
            return false;
        }
    }

    public static synchronized long enqueueDownload(Context context) {
        if (!supportsRuntime()) throw new IllegalStateException("Локальная модель требует 64-битный процессор");
        if (isReady(context)) return -1L;
        DownloadManager manager = (DownloadManager) context.getSystemService(Context.DOWNLOAD_SERVICE);
        if (manager == null) throw new IllegalStateException("Android Download Manager недоступен");

        long previous = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getLong(DOWNLOAD_ID, -1L);
        if (previous > 0 && isActive(manager, previous)) return previous;

        File target = modelFile(context);
        if (target.exists() && !target.delete()) {
            throw new IllegalStateException("Не удалось удалить неполную загрузку модели");
        }

        DownloadManager.Request request = new DownloadManager.Request(Uri.parse(MODEL_URL))
                .setTitle("Локальная модель Сказа")
                .setDescription("Qwen3 0.6B INT4 · около 328 МиБ")
                .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                .setAllowedOverMetered(true)
                .setAllowedOverRoaming(false)
                .setDestinationUri(Uri.fromFile(target));
        long id = manager.enqueue(request);
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putLong(DOWNLOAD_ID, id).apply();
        return id;
    }

    private static boolean isActive(DownloadManager manager, long id) {
        try (Cursor cursor = manager.query(new DownloadManager.Query().setFilterById(id))) {
            if (cursor == null || !cursor.moveToFirst()) return false;
            int status = cursor.getInt(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
            return status == DownloadManager.STATUS_PENDING
                    || status == DownloadManager.STATUS_RUNNING
                    || status == DownloadManager.STATUS_PAUSED;
        } catch (Exception ignored) {
            return false;
        }
    }
}
