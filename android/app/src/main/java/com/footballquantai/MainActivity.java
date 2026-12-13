package com.footballquantai;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.Button;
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

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 24, 24, 24);
        TextView title = new TextView(this);
        title.setText("FootballQuantAI\n足球胜平负概率分析");
        title.setTextSize(24);
        root.addView(title);
        Button refresh = new Button(this);
        refresh.setText("刷新体彩赛事");
        root.addView(refresh);
        status = new TextView(this);
        status.setText("点击刷新获取公开赛事数据");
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
        status.setText("正在请求数据…");
        executor.execute(() -> {
            HttpURLConnection connection = null;
            try {
                URL url = new URL(ApiConfig.BASE_URL + "/api/v1/fixtures");
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(15000);
                connection.setRequestMethod("GET");
                int code = connection.getResponseCode();
                if (code != 200) throw new Exception("服务端返回 HTTP " + code);
                java.io.InputStream in = connection.getInputStream();
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[4096]; int n;
                while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                JSONObject payload = new JSONObject(out.toString("UTF-8"));
                JSONArray fixtures = payload.optJSONArray("fixtures");
                runOnUiThread(() -> {
                    list.removeAllViews();
                    int count = fixtures == null ? 0 : fixtures.length();
                    status.setText("获取到 " + count + " 场赛事");
                    if (fixtures != null) for (int i = 0; i < fixtures.length(); i++) {
                        JSONObject item = fixtures.optJSONObject(i);
                        TextView row = new TextView(this);
                        row.setText(item.optString("match_no", "赛事") + "  " +
                            item.optString("league", "") + "\n" +
                            item.optString("home_team") + " VS " + item.optString("away_team") +
                            "\n" + item.optString("kickoff", "开赛时间待提供"));
                        row.setTextSize(16); row.setPadding(8, 18, 8, 18);
                        list.addView(row);
                        ViewDivider.add(this, list);
                    }
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> status.setText("获取失败：" + message + "\n请检查服务端地址和数据源状态。"));
            } finally { if (connection != null) connection.disconnect(); }
        });
    }

    static class ViewDivider {
        static void add(Activity a, LinearLayout parent) {
            android.view.View line = new android.view.View(a);
            line.setBackgroundColor(0xffdddddd);
            parent.addView(line, new LinearLayout.LayoutParams(-1, 1));
        }
    }

    @Override protected void onDestroy() { super.onDestroy(); executor.shutdownNow(); }
}
