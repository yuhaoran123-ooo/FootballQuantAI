package com.footballquantai;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private TextView status;
    private LinearLayout list;
    private EditText serverAddress;
    private SharedPreferences preferences;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        preferences = getSharedPreferences("football_quant_ai", MODE_PRIVATE);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 24, 24, 24);

        TextView title = new TextView(this);
        title.setText("FootballQuantAI\n足球胜平负概率分析");
        title.setTextSize(24);
        root.addView(title);

        TextView serverLabel = new TextView(this);
        serverLabel.setText("服务端地址（填写服务器 IP 或域名，端口通常为 8000）");
        root.addView(serverLabel);
        serverAddress = new EditText(this);
        serverAddress.setSingleLine(true);
        serverAddress.setText(preferences.getString("base_url", ""));
        serverAddress.setHint("例如：http://你的服务器IP:8000");
        root.addView(serverAddress);

        Button save = new Button(this);
        save.setText("保存服务端地址");
        root.addView(save);
        save.setOnClickListener(v -> {
            String address = serverAddress.getText().toString().trim();
            while (address.endsWith("/")) address = address.substring(0, address.length() - 1);
            preferences.edit().putString("base_url", address).apply();
            status.setText("服务端地址已保存");
        });

        Button refresh = new Button(this);
        refresh.setText("刷新体彩赛事");
        root.addView(refresh);
        status = new TextView(this);
        status.setText("先填写并保存服务端地址，再刷新赛事");
        root.addView(status);

        ScrollView scroll = new ScrollView(this);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(list);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        refresh.setOnClickListener(v -> loadFixtures());
        setContentView(root);
    }

    private void loadFixtures() {
        String baseUrl = preferences.getString("base_url", "").trim();
        if (baseUrl.isEmpty()) {
            status.setText("请先填写并保存服务器地址");
            return;
        }
        status.setText("正在请求赛事数据…");
        executor.execute(() -> {
            HttpURLConnection connection = null;
            try {
                URL url = new URL(baseUrl + "/api/v1/fixtures");
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(15000);
                connection.setRequestMethod("GET");
                int code = connection.getResponseCode();
                if (code != 200) throw new Exception("服务端返回 HTTP " + code);
                java.io.InputStream in = connection.getInputStream();
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[4096];
                int n;
                while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                JSONObject payload = new JSONObject(out.toString("UTF-8"));
                JSONArray fixtures = payload.optJSONArray("fixtures");
                runOnUiThread(() -> {
                    list.removeAllViews();
                    int count = fixtures == null ? 0 : fixtures.length();
                    status.setText("获取到 " + count + " 场赛事");
                    if (fixtures != null) for (int i = 0; i < fixtures.length(); i++) {
                        JSONObject item = fixtures.optJSONObject(i);
                        if (item == null) continue;
                        TextView row = new TextView(this);
                        row.setText(item.optString("match_no", "赛事") + "  " +
                            item.optString("league", "") + "\n" +
                            item.optString("home_team") + " VS " + item.optString("away_team") +
                            "\n" + item.optString("kickoff", "开赛时间待提供"));
                        row.setTextSize(16);
                        row.setPadding(8, 18, 8, 18);
                        list.addView(row);
                        View line = new View(this);
                        line.setBackgroundColor(0xffdddddd);
                        list.addView(line, new LinearLayout.LayoutParams(-1, 1));
                    }
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> status.setText("获取失败：" + message +
                    "\n请检查服务端地址、网络和数据源状态。"));
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        executor.shutdownNow();
    }
}
