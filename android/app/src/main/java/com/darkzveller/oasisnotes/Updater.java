package com.darkzveller.oasisnotes;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.SystemClock;
import android.util.Log;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Propose la dernière version publiée sur GitHub par android/publier.py.
 *
 * Rien ne s'installe sans l'accord de l'utilisateur, et Android refuse tout APK
 * qui n'est pas signé avec la même clé que l'application installée.
 */
class Updater {
    private static final String BASE_URL =
            "https://raw.githubusercontent.com/Darkzveller/Oasis_by_me/apk/";
    private static final long CHECK_INTERVAL_MS = 60 * 60 * 1000;

    private final Activity activity;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private long lastCheck = -CHECK_INTERVAL_MS;
    private AlertDialog dialog;
    private volatile boolean closed;

    Updater(Activity activity) {
        this.activity = activity;
    }

    /** À appeler à chaque ouverture ; sans réseau ou sans nouveauté, il ne se passe rien. */
    void check() {
        long now = SystemClock.elapsedRealtime();
        if (now - lastCheck < CHECK_INTERVAL_MS || (dialog != null && dialog.isShowing())) return;
        lastCheck = now;
        executor.execute(() -> {
            try {
                JSONObject latest = new JSONObject(
                        new String(readAll("version.json"), StandardCharsets.UTF_8));
                int code = latest.getInt("versionCode");
                String name = latest.getString("versionName");
                String sha256 = latest.getString("sha256");
                if (code > installedVersion()) onUi(() -> propose(code, name, sha256));
            } catch (IOException | JSONException | PackageManager.NameNotFoundException e) {
                Log.w("Updater", "Vérification impossible : " + e.getClass().getSimpleName());
            }
        });
    }

    void close() {
        closed = true;
        executor.shutdownNow();
        if (dialog != null) dialog.dismiss();
    }

    @SuppressWarnings("deprecation")
    private int installedVersion() throws PackageManager.NameNotFoundException {
        return activity.getPackageManager()
                .getPackageInfo(activity.getPackageName(), 0).versionCode;
    }

    private void propose(int code, String name, String sha256) {
        dialog = new AlertDialog.Builder(activity)
                .setTitle("Mise à jour disponible")
                .setMessage("La version " + name + " de Mes Notes est prête à être installée.")
                .setPositiveButton("Mettre à jour", (d, which) -> download(code, sha256))
                .setNegativeButton("Plus tard", null)
                .show();
    }

    private void download(int code, String sha256) {
        AlertDialog progress = new AlertDialog.Builder(activity)
                .setTitle("Mise à jour")
                .setMessage("Téléchargement…")
                .setCancelable(false)
                .show();
        dialog = progress;
        executor.execute(() -> {
            String error = null;
            try {
                install("MesNotes-" + code + ".apk", sha256, percent ->
                        onUi(() -> progress.setMessage("Téléchargement… " + percent + " %")));
            } catch (FileNotFoundException e) {
                error = "Cette version vient d'être remplacée. Réessayez dans quelques minutes.";
            } catch (IOException | RuntimeException e) {
                Log.w("Updater", "Mise à jour impossible : " + e.getClass().getSimpleName());
                error = "La mise à jour a échoué. Vérifiez votre connexion Internet.";
            }
            String message = error;
            onUi(() -> {
                progress.dismiss();
                if (message != null) {
                    lastCheck = -CHECK_INTERVAL_MS;  // nouvel essai à la prochaine ouverture
                    Toast.makeText(activity, message, Toast.LENGTH_LONG).show();
                }
            });
        });
    }

    private interface Progress {
        void show(int percent);
    }

    /** Transmet l'APK à Android, qui demande ensuite confirmation (voir InstallReceiver). */
    private void install(String file, String sha256, Progress progress) throws IOException {
        PackageInstaller installer = activity.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(
                PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(activity.getPackageName());
        int sessionId = installer.createSession(params);
        try (PackageInstaller.Session session = installer.openSession(sessionId)) {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            HttpURLConnection connection = open(file);
            try (InputStream in = connection.getInputStream();
                 OutputStream out = session.openWrite("base.apk", 0, -1)) {
                long total = connection.getContentLengthLong();
                long done = 0;
                int shown = -1;
                byte[] buffer = new byte[64 * 1024];
                for (int n; (n = in.read(buffer)) != -1; ) {
                    if (closed) throw new IOException("Application fermée");
                    out.write(buffer, 0, n);
                    digest.update(buffer, 0, n);
                    done += n;
                    int percent = total > 0 ? (int) (100 * done / total) : 0;
                    if (percent > shown) progress.show(shown = percent);
                }
                session.fsync(out);
            } finally {
                connection.disconnect();
            }
            if (!hex(digest.digest()).equals(sha256)) throw new IOException("Fichier incomplet");

            // Android complète cet Intent avec le résultat : il doit être modifiable
            int flags = PendingIntent.FLAG_UPDATE_CURRENT
                    | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
            session.commit(PendingIntent.getBroadcast(activity, sessionId,
                    new Intent(activity, InstallReceiver.class), flags).getIntentSender());
        } catch (IOException | RuntimeException e) {
            installer.abandonSession(sessionId);
            throw e;
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static HttpURLConnection open(String file) throws IOException {
        HttpURLConnection connection =
                (HttpURLConnection) new URL(BASE_URL + file).openConnection();
        connection.setConnectTimeout(15000);
        connection.setReadTimeout(30000);
        connection.setRequestProperty("Accept-Encoding", "identity");  // taille exacte pour le %
        return connection;
    }

    private static byte[] readAll(String file) throws IOException {
        HttpURLConnection connection = open(file);
        connection.setUseCaches(false);
        try (InputStream in = connection.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            for (int n; (n = in.read(buffer)) != -1; ) out.write(buffer, 0, n);
            return out.toByteArray();
        } finally {
            connection.disconnect();
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder text = new StringBuilder();
        for (byte b : bytes) text.append(String.format(Locale.ROOT, "%02x", b));
        return text.toString();
    }

    private void onUi(Runnable action) {
        activity.runOnUiThread(() -> {
            if (!closed) action.run();
        });
    }
}
