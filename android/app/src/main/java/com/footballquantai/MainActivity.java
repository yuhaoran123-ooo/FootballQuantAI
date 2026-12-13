package com.footballquantai;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.content.Intent;
import android.net.Uri;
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
    private EditText homeTeamInput;
    private EditText awayTeamInput;
    private TextView predictionResult;
    private TextView modelStatus;
    private TextView syncStatus;
    private JSONObject selectedHadOdds;
    private String selectedHomeTeam = "";
    private String selectedAwayTeam = "";
    private final Handler refreshHandler = new Handler(Looper.getMainLooper());
    private final Runnable periodicRefresh = new Runnable() {
        @Override public void run() {
            if (!isFinishing() && !preferences.getString("base_url", "").trim().isEmpty()) {
                loadFixtures();
            }
            refreshHandler.postDelayed(this, 5 * 60 * 1000L);
        }
    };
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
        refresh.setText("立即刷新体彩赛事");
        root.addView(refresh);
        syncStatus = new TextView(this);
        syncStatus.setText("数据同步状态：尚未同步");
        root.addView(syncStatus);

        TextView predictTitle = new TextView(this);
        predictTitle.setText("历史数据球队预测");
        predictTitle.setTextSize(19);
        root.addView(predictTitle);
        homeTeamInput = new EditText(this);
        homeTeamInput.setSingleLine(true);
        homeTeamInput.setHint("输入主队名称（需与历史数据一致）");
        root.addView(homeTeamInput);
        awayTeamInput = new EditText(this);
        awayTeamInput.setSingleLine(true);
        awayTeamInput.setHint("输入客队名称（需与历史数据一致）");
        root.addView(awayTeamInput);
        Button predict = new Button(this);
        predict.setText("计算胜平负概率");
        root.addView(predict);
        predictionResult = new TextView(this);
        predictionResult.setText("导入双方历史赛果后即可预测；每队至少需要5场历史记录。");
        root.addView(predictionResult);

        Button modelCheck = new Button(this);
        modelCheck.setText("查看历史数据与模型回测");
        root.addView(modelCheck);
        Button importHistory = new Button(this);
        importHistory.setText("导入历史赛果 CSV");
        root.addView(importHistory);
        importHistory.setOnClickListener(v -> chooseHistoryCsv());
        modelStatus = new TextView(this);
        modelStatus.setText("尚未读取历史数据统计");
        root.addView(modelStatus);

        status = new TextView(this);
        status.setText("先填写并保存服务端地址，再刷新赛事");
        root.addView(status);

        ScrollView scroll = new ScrollView(this);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(list);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        refresh.setOnClickListener(v -> loadFixtures());
        predict.setOnClickListener(v -> predictTeams());
        modelCheck.setOnClickListener(v -> loadModelStats());
        setContentView(root);
        if (!preferences.getString("base_url", "").trim().isEmpty()) loadFixtures();
    }

    @Override protected void onResume() {
        super.onResume();
        refreshHandler.removeCallbacks(periodicRefresh);
        refreshHandler.postDelayed(periodicRefresh, 5 * 60 * 1000L);
    }

    @Override protected void onPause() {
        refreshHandler.removeCallbacks(periodicRefresh);
        super.onPause();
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
                URL url = new URL(baseUrl + "/api/v1/fixtures?refresh=true");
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
                String lastSync = payload.optString("last_success_at", "时间未知");
                runOnUiThread(() -> {
                    syncStatus.setText("数据源：体彩公开接口\n最近成功同步：" + lastSync +
                        "\n当前赛事：" + (fixtures == null ? 0 : fixtures.length()) + " 场；前台每5分钟自动刷新");
                    list.removeAllViews();
                    int count = fixtures == null ? 0 : fixtures.length();
                    status.setText("获取到 " + count + " 场赛事");
                    if (fixtures != null) for (int i = 0; i < fixtures.length(); i++) {
                        JSONObject item = fixtures.optJSONObject(i);
                        if (item == null) continue;
                        TextView row = new TextView(this);
                        String oddsText = "";
                        JSONObject hadOdds = item.optJSONObject("odds_had");
                        if (hadOdds != null) {
                            oddsText = "\n竞彩胜平负：主 " + hadOdds.optDouble("home") +
                                " / 平 " + hadOdds.optDouble("draw") +
                                " / 客 " + hadOdds.optDouble("away");
                        }
                        row.setText(item.optString("match_no", "赛事") + "  " +
                            item.optString("league", "") + "\n" +
                            item.optString("home_team") + " VS " + item.optString("away_team") +
                            "\n" + item.optString("kickoff", "开赛时间待提供") + oddsText);
                        row.setTextSize(16);
                        row.setPadding(8, 18, 8, 18);
                        final String fixtureHome = item.optString("home_team");
                        final String fixtureAway = item.optString("away_team");
                        final JSONObject fixtureOdds = hadOdds;
                        row.setOnClickListener(v -> {
                            homeTeamInput.setText(fixtureHome);
                            awayTeamInput.setText(fixtureAway);
                            selectedHomeTeam = fixtureHome;
                            selectedAwayTeam = fixtureAway;
                            selectedHadOdds = fixtureOdds;
                            status.setText(fixtureOdds == null
                                ? "已选择赛事；无完整竞彩赔率，将仅运行历史模型"
                                : "已选择赛事；点击预测可同时比较历史模型与竞彩市场概率");
                        });
                        list.addView(row);
                        View line = new View(this);
                        line.setBackgroundColor(0xffdddddd);
                        list.addView(line, new LinearLayout.LayoutParams(-1, 1));
                    }
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> {
                    status.setText("获取失败：" + message +
                        "\n请检查服务端地址、网络和数据源状态。");
                    syncStatus.setText("数据同步失败：保留上次显示；请检查服务器和体彩接口连通性。");
                });
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }


    private void predictTeams() {
        String baseUrl = preferences.getString("base_url", "").trim();
        String home = homeTeamInput.getText().toString().trim();
        String away = awayTeamInput.getText().toString().trim();
        if (baseUrl.isEmpty()) {
            status.setText("请先填写并保存服务器地址");
            return;
        }
        if (home.isEmpty() || away.isEmpty()) {
            predictionResult.setText("请填写主队和客队名称");
            return;
        }
        status.setText("正在计算球队模型概率…");
        executor.execute(() -> {
            HttpURLConnection connection = null;
            try {
                boolean compareMarket = selectedHadOdds != null &&
                    home.equals(selectedHomeTeam) && away.equals(selectedAwayTeam);
                URL url = new URL(baseUrl + (compareMarket
                    ? "/api/v1/predict/compare" : "/api/v1/predict/team"));
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(15000);
                connection.setRequestMethod("POST");
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                JSONObject request = new JSONObject();
                request.put("home_team", home);
                request.put("away_team", away);
                if (compareMarket) {
                    request.put("home_odds", selectedHadOdds.optDouble("home"));
                    request.put("draw_odds", selectedHadOdds.optDouble("draw"));
                    request.put("away_odds", selectedHadOdds.optDouble("away"));
                }
                byte[] body = request.toString().getBytes("UTF-8");
                connection.getOutputStream().write(body);
                int code = connection.getResponseCode();
                java.io.InputStream stream = code >= 200 && code < 300
                    ? connection.getInputStream() : connection.getErrorStream();
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[4096];
                int n;
                while ((n = stream.read(buffer)) != -1) out.write(buffer, 0, n);
                String responseText = out.toString("UTF-8");
                if (code != 200) throw new Exception("HTTP " + code + "：" + responseText);
                JSONObject payload = new JSONObject(responseText);
                JSONObject teams = payload.getJSONObject("teams");
                JSONObject prediction = compareMarket
                    ? payload.getJSONObject("model") : payload.getJSONObject("prediction");
                String result = home + " VS " + away +
                    "\n历史模型概率" +
                    "\n主胜：" + prediction.optDouble("home_win") * 100 + "%" +
                    "\n平局：" + prediction.optDouble("draw") * 100 + "%" +
                    "\n客胜：" + prediction.optDouble("away_win") * 100 + "%" +
                    "\n预期进球：" + teams.optDouble("expected_goals_home") + " - " +
                    teams.optDouble("expected_goals_away") +
                    "\nElo：" + teams.optDouble("elo_home") + " / " + teams.optDouble("elo_away");
                if (compareMarket) {
                    JSONObject market = payload.getJSONObject("market");
                    JSONObject diff = payload.getJSONObject("model_minus_market");
                    result += "\n\n竞彩市场归一化概率" +
                        "\n主胜：" + market.optDouble("home_win") * 100 + "%" +
                        "\n平局：" + market.optDouble("draw") * 100 + "%" +
                        "\n客胜：" + market.optDouble("away_win") * 100 + "%" +
                        "\n\n模型 - 市场差值" +
                        "\n主胜：" + diff.optDouble("home_win") * 100 + "个百分点" +
                        "\n平局：" + diff.optDouble("draw") * 100 + "个百分点" +
                        "\n客胜：" + diff.optDouble("away_win") * 100 + "个百分点";
                } else {
                    result += "\n当前未选择带完整赔率的赛事，未进行市场概率比较。";
                }
                result += "\n\n注意：模型尚未充分校准，概率不代表赛果保证。";
                final String displayResult = result;
                runOnUiThread(() -> {
                    predictionResult.setText(displayResult);
                    status.setText(compareMarket
                        ? "模型与竞彩市场概率对比完成"
                        : "历史模型计算完成（仅供概率参考）");
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> {
                    predictionResult.setText("预测暂不可用：" + message);
                    status.setText("请确认服务器已部署、球队名称与历史数据一致，且双方各有至少5场记录。");
                });
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }


    private static final int REQUEST_HISTORY_CSV = 1201;

    private void chooseHistoryCsv() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        try {
            startActivityForResult(intent, REQUEST_HISTORY_CSV);
        } catch (Exception e) {
            status.setText("无法打开文件选择器：" + e.getMessage());
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_HISTORY_CSV && resultCode == RESULT_OK &&
            data != null && data.getData() != null) {
            uploadHistoryCsv(data.getData());
        }
    }

    private void uploadHistoryCsv(Uri uri) {
        String baseUrl = preferences.getString("base_url", "").trim();
        if (baseUrl.isEmpty()) {
            status.setText("请先填写并保存服务端地址");
            return;
        }
        status.setText("正在读取并导入历史赛果 CSV…");
        executor.execute(() -> {
            HttpURLConnection connection = null;
            try {
                java.io.InputStream input = getContentResolver().openInputStream(uri);
                if (input == null) throw new Exception("无法读取所选文件");
                java.io.ByteArrayOutputStream fileBytes = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[8192];
                int n;
                while ((n = input.read(buffer)) != -1) fileBytes.write(buffer, 0, n);
                input.close();
                String csv = fileBytes.toString("UTF-8");
                URL url = new URL(baseUrl + "/api/v1/history/import-csv");
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(30000);
                connection.setRequestMethod("POST");
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "text/plain; charset=UTF-8");
                connection.getOutputStream().write(csv.getBytes("UTF-8"));
                int code = connection.getResponseCode();
                java.io.InputStream responseStream = code >= 200 && code < 300
                    ? connection.getInputStream() : connection.getErrorStream();
                java.io.ByteArrayOutputStream responseBytes = new java.io.ByteArrayOutputStream();
                while ((n = responseStream.read(buffer)) != -1) responseBytes.write(buffer, 0, n);
                String responseText = responseBytes.toString("UTF-8");
                if (code != 200) throw new Exception("HTTP " + code + "：" + responseText);
                JSONObject result = new JSONObject(responseText);
                String message = "导入完成：新增 " + result.optInt("inserted") +
                    " 场，更新 " + result.optInt("updated") + " 场";
                runOnUiThread(() -> {
                    status.setText(message);
                    modelStatus.setText(message + "\n请重新查看历史数据与回测指标。");
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> status.setText("历史赛果导入失败：" + message));
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }

    private void loadModelStats() {
        String baseUrl = preferences.getString("base_url", "").trim();
        if (baseUrl.isEmpty()) {
            status.setText("请先填写并保存服务器地址");
            return;
        }
        status.setText("正在读取历史数据与回测指标…");
        executor.execute(() -> {
            try {
                JSONObject history = getJson(baseUrl + "/api/v1/history/summary");
                String historyText = "历史比赛：" + history.optInt("matches") +
                    " 场\n球队数量：" + history.optInt("teams") +
                    "\n最新赛果日期：" + history.optString("latest_match_date", "暂无");
                String backtestText;
                try {
                    JSONObject backtest = getJson(baseUrl + "/api/v1/model/backtest?min_matches=5");
                    backtestText = "\n\n滚动回测（仅历史样本）\n样本数：" +
                        backtest.optInt("evaluated_matches") +
                        "\n准确率：" + backtest.optDouble("accuracy") * 100 + "%" +
                        "\nBrier Score：" + backtest.optDouble("brier_score") +
                        "\nLog Loss：" + backtest.optDouble("log_loss");
                } catch (Exception e) {
                    backtestText = "\n\n暂无法回测：" + e.getMessage();
                }
                final String result = historyText + backtestText +
                    "\n注意：指标仅对当前导入数据有效，不代表未来命中率。";
                runOnUiThread(() -> {
                    modelStatus.setText(result);
                    status.setText("历史数据统计已更新");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    modelStatus.setText("读取失败：" + e.getMessage());
                    status.setText("请确认服务器已部署且网络可访问。");
                });
            }
        });
    }

    private JSONObject getJson(String address) throws Exception {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(address).openConnection();
            connection.setConnectTimeout(10000);
            connection.setReadTimeout(15000);
            connection.setRequestMethod("GET");
            int code = connection.getResponseCode();
            java.io.InputStream stream = code >= 200 && code < 300
                ? connection.getInputStream() : connection.getErrorStream();
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            int n;
            while ((n = stream.read(buffer)) != -1) out.write(buffer, 0, n);
            String response = out.toString("UTF-8");
            if (code != 200) throw new Exception("HTTP " + code + "：" + response);
            return new JSONObject(response);
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        refreshHandler.removeCallbacks(periodicRefresh);
        executor.shutdownNow();
    }
}
