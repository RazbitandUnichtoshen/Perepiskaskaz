package com.skaz.manager;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

/** Optional boot start. The user must enable it in the app first. */
public class BootReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        if (!context.getSharedPreferences("skaz_runtime", Context.MODE_PRIVATE)
                .getBoolean("auto_start", false)) return;
        try {
            String telegramToken = CredentialStore.get(context, "telegram_token");
            // OpenRouter is optional: the offline dialogue core must still start after reboot.
            if (telegramToken == null || telegramToken.trim().isEmpty()) return;
            Intent service = new Intent(context, BotRuntimeService.class);
            service.setAction(BotRuntimeService.ACTION_TELEGRAM_BOT);
            if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(service);
            else context.startService(service);
        } catch (Exception ignored) {
            // The app will show the problem on the next manual launch.
        }
    }
}
