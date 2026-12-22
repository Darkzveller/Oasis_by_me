package com.darkzveller.oasisnotes;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Supplier;

/** Affiche l'interface web embarquée et relie sa connexion au code Python. */
public class MainActivity extends Activity {
    private static final int REQUEST_SAVE_DOCUMENT = 1;
    private static final String INTERNAL_ERROR =
            "{\"ok\":false,\"error\":\"Erreur interne de l'application.\"}";
    // Domaine réservé par Android au contenu embarqué : il n'existe pas sur Internet
    private static final String HOST = "appassets.androidplatform.net";

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView webView;
    private Updater updater;
    private byte[] documentToSave;  // en attente du choix de l'emplacement

    @Override
    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.TRANSPARENT);
        webView.getSettings().setJavaScriptEnabled(true);
        webView.getSettings().setDomStorageEnabled(true);
        webView.getSettings().setAllowFileAccess(false);
        webView.getSettings().setAllowContentAccess(false);
        webView.addJavascriptInterface(new Bridge(), "OasisAndroid");
        webView.setWebViewClient(new LocalPageClient());

        // Le conteneur garde la page hors de la barre d'état et du clavier
        FrameLayout root = new FrameLayout(this);
        root.setFitsSystemWindows(true);
        root.addView(webView);
        setContentView(root);

        webView.loadUrl("https://" + HOST + "/");
        updater = new Updater(this);
    }

    @Override
    protected void onStart() {
        super.onStart();
        updater.check();
    }

    /** Le bouton retour ferme d'abord le détail d'une note, puis met l'app en arrière-plan. */
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        String js = "(() => { const o = document.getElementById('modalOverlay');"
                + " if (!o || !o.classList.contains('open')) return false;"
                + " document.getElementById('modalClose').click(); return true; })()";
        webView.evaluateJavascript(js, closed -> {
            if (!"true".equals(closed)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onDestroy() {
        updater.close();
        // Ferme la session OASIS restée ouverte pour les documents
        executor.execute(() -> python("logout"));
        executor.shutdown();
        webView.destroy();
        webView = null;
        super.onDestroy();
    }

    private static PyObject python(String function, Object... args) {
        return Python.getInstance().getModule("mobile_bridge").callAttr(function, args);
    }

    /** Demande où enregistrer le document : aucune permission de stockage n'est nécessaire. */
    @SuppressWarnings("deprecation")
    private void askWhereToSave(String name, String mimeType, byte[] content) {
        if (webView == null) return;  // application fermée entre-temps
        documentToSave = content;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType(mimeType)
                .putExtra(Intent.EXTRA_TITLE, name);
        try {
            startActivityForResult(intent, REQUEST_SAVE_DOCUMENT);
        } catch (ActivityNotFoundException e) {
            documentToSave = null;
            toast("Aucune application ne permet d'enregistrer le document.");
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent result) {
        super.onActivityResult(requestCode, resultCode, result);
        if (requestCode != REQUEST_SAVE_DOCUMENT) return;
        byte[] content = documentToSave;
        documentToSave = null;
        if (resultCode != RESULT_OK || result == null || result.getData() == null) return;
        if (content == null) {
            // Android a fermé l'application pendant le choix de l'emplacement
            toast("Document non enregistré. Téléchargez-le à nouveau.");
            return;
        }
        Uri uri = result.getData();
        executor.execute(() -> {
            try (OutputStream out = getContentResolver().openOutputStream(uri)) {
                if (out == null) throw new IOException("Emplacement inaccessible");
                out.write(content);
            } catch (IOException | SecurityException e) {
                runOnUiThread(() -> toast("Le document n'a pas pu être enregistré."));
                return;
            }
            runOnUiThread(() -> openDocument(uri));
        });
    }

    private void openDocument(Uri uri) {
        Intent intent = new Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, getContentResolver().getType(uri))
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException e) {
            toast("Document enregistré. Aucune application ne peut l'ouvrir.");
        }
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }

    /** Méthodes appelées par android_bridge.js ; chacune répond avec l'identifiant reçu. */
    private class Bridge {
        @JavascriptInterface
        public void login(int id, String body) {
            answer(id, () -> python("login", body).toString());
        }

        @JavascriptInterface
        public void logout(int id) {
            answer(id, () -> python("logout").toString());
        }

        @JavascriptInterface
        public void download(int id, String documentId) {
            answer(id, () -> {
                // [réponse JSON, nom, type, contenu], les trois derniers vides en cas d'erreur
                List<PyObject> file = python("download", documentId).asList();
                if (file.get(3) != null) {
                    String name = file.get(1).toString();
                    String mimeType = file.get(2).toString();
                    byte[] content = file.get(3).toJava(byte[].class);
                    runOnUiThread(() -> askWhereToSave(name, mimeType, content));
                }
                return file.get(0).toString();
            });
        }

        private void answer(int id, Supplier<String> work) {
            executor.execute(() -> {
                String reply;
                try {
                    reply = work.get();
                } catch (RuntimeException e) {
                    reply = INTERNAL_ERROR;
                }
                String js = "__oasisReply(" + id + "," + JSONObject.quote(reply) + ")";
                runOnUiThread(() -> {
                    if (webView != null) webView.evaluateJavascript(js, null);
                });
            });
        }
    }

    private class LocalPageClient extends WebViewClient {
        /** Aucune autre page ne doit s'ouvrir ici : elle aurait accès au pont Python. */
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !HOST.equals(request.getUrl().getHost());
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            if (!HOST.equals(request.getUrl().getHost())) return null;
            try {
                String path = request.getUrl().getPath();
                if ("/".equals(path)) {
                    String html = new String(readAsset("index.html"), StandardCharsets.UTF_8);
                    html = html.replaceFirst("<head>",
                            "<head><script src=\"/android_bridge.js\"></script>");
                    return response("text/html", html.getBytes(StandardCharsets.UTF_8));
                }
                if ("/android_bridge.js".equals(path)) {
                    return response("text/javascript", readAsset("android_bridge.js"));
                }
                if ("/logo.png".equals(path)) return response("image/png", readAsset("logo.png"));
            } catch (IOException e) {
                throw new IllegalStateException("Interface absente de l'APK", e);
            }
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null,
                    new ByteArrayInputStream(new byte[0]));
        }

        private WebResourceResponse response(String mime, byte[] content) {
            return new WebResourceResponse(mime, "utf-8", new ByteArrayInputStream(content));
        }

        private byte[] readAsset(String name) throws IOException {
            try (InputStream in = getAssets().open(name)) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buffer = new byte[8192];
                for (int n; (n = in.read(buffer)) != -1; ) out.write(buffer, 0, n);
                return out.toByteArray();
            }
        }
    }
}
