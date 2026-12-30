package com.movietracker.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.util.Base64;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import androidx.webkit.WebViewAssetLoader;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/**
 * Movie Tracker for Android.
 *
 * The whole app is a web app that is packed inside this APK (in assets/www).
 * This activity just shows it in a WebView and connects it to the phone:
 *   - the files are served from a secure https address that only exists inside
 *     the app, so storage, password hashing and offline use all work;
 *   - the picture chooser ("Choose photo") opens Android's own picker;
 *   - the movies.json backup opens Android's own "save as" dialog;
 *   - links to other websites (Namava, Filimo, OMDb key page) open in the browser;
 *   - the Back button goes back inside the app before it closes it.
 */
public class MainActivity extends Activity {

    /** The made-up address the packed files are served from. Never leaves the phone. */
    private static final String HOST = "appassets.androidplatform.net";
    private static final String START_URL = "https://" + HOST + "/assets/www/index.html";

    private static final int REQUEST_PICK_IMAGE = 1;
    private static final int REQUEST_SAVE_FILE = 2;

    private WebView webView;
    private ValueCallback<Uri[]> pendingImagePicker;
    private byte[] pendingSaveBytes;

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#0B0B12"));
        setContentView(webView);

        final WebViewAssetLoader assetLoader = new WebViewAssetLoader.Builder()
                .setDomain(HOST)
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);      // localStorage, sessionStorage and IndexedDB
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);     // lets the picked picture be read
        settings.setSupportMultipleWindows(false);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                // Our own files come from the APK; everything else (OMDb, posters) goes to the network.
                return assetLoader.shouldInterceptRequest(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (HOST.equals(uri.getHost())) {
                    return false;                 // stay inside the app
                }
                openInBrowser(uri);               // any other website opens outside the app
                return true;
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (pendingImagePicker != null) {
                    pendingImagePicker.onReceiveValue(null);
                }
                pendingImagePicker = callback;

                Intent pick = new Intent(Intent.ACTION_GET_CONTENT);
                pick.addCategory(Intent.CATEGORY_OPENABLE);

                // The page says what it wants: pictures for posters, a .json file for importing.
                boolean wantsImage = false;
                String[] accepted = params != null ? params.getAcceptTypes() : null;
                if (accepted != null) {
                    for (String type : accepted) {
                        if (type != null && type.startsWith("image")) {
                            wantsImage = true;
                        }
                    }
                }
                pick.setType(wantsImage ? "image/*" : "*/*");

                try {
                    startActivityForResult(
                            Intent.createChooser(pick, wantsImage ? "Choose a poster" : "Choose a file"),
                            REQUEST_PICK_IMAGE);
                } catch (ActivityNotFoundException e) {
                    pendingImagePicker = null;
                    callback.onReceiveValue(null);
                    return false;
                }
                return true;
            }
        });

        // The web app calls AndroidBridge.saveText(...) when it is inside this shell.
        webView.addJavascriptInterface(new Bridge(), "AndroidBridge");

        webView.loadUrl(START_URL);
    }

    /** What the web app is allowed to ask of the phone. Only our own pages are ever loaded. */
    private class Bridge {
        @JavascriptInterface
        public void saveText(final String fileName, final String mimeType, final String text) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    startSave(fileName, mimeType, text.getBytes(StandardCharsets.UTF_8));
                }
            });
        }

        /** For files that are not text, such as the Year in review picture. */
        @JavascriptInterface
        public void saveBase64(final String fileName, final String mimeType, final String base64) {
            final byte[] bytes = Base64.decode(base64, Base64.DEFAULT);
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    startSave(fileName, mimeType, bytes);
                }
            });
        }
    }

    private void startSave(String fileName, String mimeType, byte[] bytes) {
        pendingSaveBytes = bytes;

        Intent save = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        save.addCategory(Intent.CATEGORY_OPENABLE);
        save.setType(mimeType);
        save.putExtra(Intent.EXTRA_TITLE, fileName);

        try {
            startActivityForResult(save, REQUEST_SAVE_FILE);
        } catch (ActivityNotFoundException e) {
            pendingSaveBytes = null;
            Toast.makeText(this, "This phone cannot save files from here", Toast.LENGTH_LONG).show();
        }
    }

    private void writeFile(Uri uri, byte[] bytes) {
        try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
            if (out == null) {
                throw new IOException("no output stream");
            }
            out.write(bytes);
            Toast.makeText(this, "Saved", Toast.LENGTH_SHORT).show();
        } catch (IOException e) {
            Toast.makeText(this, "Could not save the file", Toast.LENGTH_LONG).show();
        }
    }

    private void openInBrowser(Uri uri) {
        String scheme = uri.getScheme();
        if (!"http".equals(scheme) && !"https".equals(scheme)) {
            return;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "No app can open this link", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);

        if (requestCode == REQUEST_PICK_IMAGE) {
            if (pendingImagePicker == null) {
                return;
            }
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                result = new Uri[]{data.getData()};
            }
            pendingImagePicker.onReceiveValue(result);
            pendingImagePicker = null;

        } else if (requestCode == REQUEST_SAVE_FILE) {
            if (resultCode == RESULT_OK && data != null && data.getData() != null
                    && pendingSaveBytes != null) {
                writeFile(data.getData(), pendingSaveBytes);
            }
            pendingSaveBytes = null;
        }
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
    }
}
