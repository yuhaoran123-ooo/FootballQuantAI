package com.footballquantai;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.content.Intent;
import android.net.Uri;
import android.view.View;
import android.view.Gravity;
import android.graphics.Color;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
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
    private ProbabilityChartView probabilityChart;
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
        int bg = Color.rgb(9, 15, 27), panel = Color.rgb(19, 29, 47);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        ScrollView page = new ScrollView(this);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(18), dp(22), dp(18), dp(28));

        TextView eyebrow = makeText("FOOTBALL QUANT  /  MATCH INTELLIGENCE", 10, 0xff64d8bd, true);
        content.addView(eyebrow);
        TextView title = makeText("比赛数据中心", 27, Color.WHITE, true);
        LinearLayout.LayoutParams titleLp = new LinearLayout.LayoutParams(-1, -2);
        titleLp.topMargin = dp(5); content.addView(title, titleLp);
        TextView subtitle = makeText("体彩赛程 · 赔率分析 · 胜平负概率", 13, 0xff9aabc4, false);
        content.addView(subtitle);

        LinearLayout serverCard = card(panel);
        TextView serverTitle = makeText("数据服务连接", 16, Color.WHITE, true);
        serverCard.addView(serverTitle);
        serverAddress = new EditText(this);
        serverAddress.setSingleLine(true);
        serverAddress.setTextColor(Color.WHITE);
        serverAddress.setHintTextColor(0xff8292aa);
        serverAddress.setHint("http://服务器IP:8000");
        serverAddress.setText(preferences.getString("base_url", ""));
        serverAddress.setPadding(dp(12), dp(10), dp(12), dp(10));
        serverAddress.setBackground(roundRect(0xff101b2d, 10));
        LinearLayout.LayoutParams inputLp = new LinearLayout.LayoutParams(-1, dp(48));
        inputLp.topMargin = dp(12); serverCard.addView(serverAddress, inputLp);
        Button save = makeButton("保存地址", 0xff263a56);
        Button refresh = makeButton("同步体彩赛事", 0xff0b9d82);
        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams actionLp = new LinearLayout.LayoutParams(0, dp(46), 1);
        actionLp.topMargin = dp(10); actionLp.rightMargin = dp(6);
        actions.addView(save, actionLp);
        LinearLayout.LayoutParams refreshLp = new LinearLayout.LayoutParams(0, dp(46), 1);
        refreshLp.topMargin = dp(10); refreshLp.leftMargin = dp(6);
        actions.addView(refresh, refreshLp);
        serverCard.addView(actions);
        content.addView(serverCard, sectionLp());

        LinearLayout syncCard = card(0xff102b35);
        syncStatus = makeText("数据同步状态：等待连接", 12, 0xffa9e8d9, false);
        syncCard.addView(syncStatus);
        content.addView(syncCard, sectionLp());

        TextView fixturesTitle = makeText("今日赛事", 20, Color.WHITE, true);
        content.addView(fixturesTitle, sectionLp());
        TextView fixturesHint = makeText("选择一场比赛查看概率分析", 12, 0xff8fa1ba, false);
        content.addView(fixturesHint);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        content.addView(list, sectionLp());

        LinearLayout predictCard = card(panel);
        TextView predictTitle = makeText("手动分析", 17, Color.WHITE, true);
        predictCard.addView(predictTitle);
        homeTeamInput = makeEdit("主队名称");
        awayTeamInput = makeEdit("客队名称");
        LinearLayout.LayoutParams teamLp = new LinearLayout.LayoutParams(-1, dp(48));
        teamLp.topMargin = dp(10); predictCard.addView(homeTeamInput, teamLp);
        LinearLayout.LayoutParams awayLp = new LinearLayout.LayoutParams(-1, dp(48));
        awayLp.topMargin = dp(8); predictCard.addView(awayTeamInput, awayLp);
        Button predict = makeButton("计算胜平负概率", 0xff0b9d82);
        LinearLayout.LayoutParams predictLp = new LinearLayout.LayoutParams(-1, dp(48));
        predictLp.topMargin = dp(12); predictCard.addView(predict, predictLp);
        predictionResult = makeText("选择上方带赔率赛事，可直接计算市场隐含概率。历史模型需要足够的真实完赛数据。", 14, 0xffdce6f4, false);
        predictionResult.setPadding(0, dp(14), 0, dp(4));
        predictCard.addView(predictionResult);
        probabilityChart = new ProbabilityChartView(this);
        probabilityChart.setVisibility(View.GONE);
        LinearLayout.LayoutParams chartLp = new LinearLayout.LayoutParams(-1, dp(126));
        chartLp.topMargin = dp(8);
        predictCard.addView(probabilityChart, chartLp);
        content.addView(predictCard, sectionLp());

        LinearLayout toolsCard = card(panel);
        Button modelCheck = makeButton("历史数据 / 模型回测", 0xff263a56);
        Button syncHistory = makeButton("立即采集历史完赛数据", 0xff0b806e);
        Button importHistory = makeButton("导入历史赛果 CSV", 0xff263a56);
        toolsCard.addView(modelCheck);
        LinearLayout.LayoutParams syncLp = new LinearLayout.LayoutParams(-1, dp(44));
        syncLp.topMargin = dp(8); toolsCard.addView(syncHistory, syncLp);
        LinearLayout.LayoutParams importLp = new LinearLayout.LayoutParams(-1, dp(44));
        importLp.topMargin = dp(8); toolsCard.addView(importHistory, importLp);
        modelStatus = makeText("历史数据尚未读取", 12, 0xff9aabc4, false);
        modelStatus.setPadding(0, dp(10), 0, 0);
        toolsCard.addView(modelStatus);
        content.addView(toolsCard, sectionLp());

        status = makeText("请连接服务器并同步赛事", 12, 0xff91a1b8, false);
        LinearLayout.LayoutParams statusLp = sectionLp();
        statusLp.topMargin = dp(14); content.addView(status, statusLp);

        page.addView(content);
        root.addView(page, new LinearLayout.LayoutParams(-1, -1));
        setContentView(root);

        save.setOnClickListener(v -> {
            String address = serverAddress.getText().toString().trim();
            while (address.endsWith("/")) address = address.substring(0, address.length() - 1);
            preferences.edit().putString("base_url", address).apply();
            status.setText("服务器地址已保存");
        });
        refresh.setOnClickListener(v -> loadFixtures());
        predict.setOnClickListener(v -> predictTeams());
        modelCheck.setOnClickListener(v -> loadModelStats());
        syncHistory.setOnClickListener(v -> syncHistoryNow());
        importHistory.setOnClickListener(v -> chooseHistoryCsv());
        if (!preferences.getString("base_url", "").trim().isEmpty()) loadFixtures();
    }

    private int dp(float value) { return (int)(value * getResources().getDisplayMetrics().density + 0.5f); }

    private GradientDrawable roundRect(int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color); shape.setCornerRadius(dp(radius));
        return shape;
    }

    private LinearLayout card(int color) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(15), dp(15), dp(15), dp(15));
        box.setBackground(roundRect(color, 16));
        return box;
    }

    private LinearLayout.LayoutParams sectionLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(14); return lp;
    }

    private TextView makeText(String value, int size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value); view.setTextSize(size); view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return view;
    }

    private Button makeButton(String value, int color) {
        Button button = new Button(this);
        button.setText(value); button.setTextColor(Color.WHITE);
        button.setTextSize(13); button.setAllCaps(false);
        button.setBackground(roundRect(color, 12));
        return button;
    }

    private EditText makeEdit(String hint) {
        EditText edit = new EditText(this);
        edit.setSingleLine(true); edit.setTextColor(Color.WHITE);
        edit.setHintTextColor(0xff8292aa); edit.setHint(hint);
        edit.setPadding(dp(12), dp(8), dp(12), dp(8));
        edit.setBackground(roundRect(0xff101b2d, 10));
        return edit;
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
                        row.setTextSize(14);
                        row.setTextColor(0xffe5edf8);
                        row.setPadding(dp(14), dp(15), dp(14), dp(15));
                        row.setBackground(roundRect(0xff132139, 14));
                        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(-1, -2);
                        rowLp.bottomMargin = dp(9);
                        row.setLayoutParams(rowLp);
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
                JSONObject teams = payload.optJSONObject("teams");
                JSONObject model = compareMarket ? payload.optJSONObject("model") : payload.optJSONObject("prediction");
                JSONObject market = compareMarket ? payload.optJSONObject("market") : null;
                boolean hasModel = model != null;
                JSONObject prediction = hasModel ? model : market;
                if (prediction == null) throw new Exception("服务端没有返回可用概率，请检查赔率或历史数据。");
                String result = home + " VS " + away +
                    (hasModel ? "\n历史数据模型概率" : "\n市场赔率归一化概率（非独立模型）") +
                    "\n主胜  " + String.format(java.util.Locale.US, "%.1f%%", prediction.optDouble("home_win") * 100) +
                    "\n平局  " + String.format(java.util.Locale.US, "%.1f%%", prediction.optDouble("draw") * 100) +
                    "\n客胜  " + String.format(java.util.Locale.US, "%.1f%%", prediction.optDouble("away_win") * 100);
                if (hasModel && teams != null) {
                    result += "\n\n预期进球  " + teams.optDouble("expected_goals_home") +
                        " - " + teams.optDouble("expected_goals_away") +
                        "\nElo  " + teams.optDouble("elo_home") + " / " + teams.optDouble("elo_away");
                }
                if (compareMarket && market != null && hasModel) {
                    JSONObject diff = payload.optJSONObject("model_minus_market");
                    result += "\n\n市场概率  " +
                        String.format(java.util.Locale.US, "%.1f%% / %.1f%% / %.1f%%",
                            market.optDouble("home_win") * 100, market.optDouble("draw") * 100,
                            market.optDouble("away_win") * 100);
                    if (diff != null) result += "\n模型 - 市场  " +
                        String.format(java.util.Locale.US, "%+.1f / %+.1f / %+.1f 个百分点",
                            diff.optDouble("home_win") * 100, diff.optDouble("draw") * 100,
                            diff.optDouble("away_win") * 100);
                } else if (compareMarket && !hasModel) {
                    result += "\n\n历史模型暂不可用：" + payload.optString("model_unavailable_reason", "历史赛果不足");
                } else if (!compareMarket) {
                    result += "\n当前未选择带完整赔率的赛事。";
                }
                result += "\n\n注意：模型尚未充分校准，概率不代表赛果保证。";
                final String displayResult = result;
                runOnUiThread(() -> {
                    predictionResult.setText(displayResult);
                    probabilityChart.setProbabilities(
                        prediction.optDouble("home_win"),
                        prediction.optDouble("draw"),
                        prediction.optDouble("away_win"));
                    probabilityChart.setVisibility(View.VISIBLE);
                    status.setText(hasModel ? "历史模型与市场概率计算完成" :
                        "市场赔率概率计算完成；历史模型数据不足");
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> {
                    predictionResult.setText("预测暂不可用：" + message);
                    status.setText("计算失败：请检查服务器、赛事赔率或历史数据。");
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


    private void syncHistoryNow() {
        String baseUrl = preferences.getString("base_url", "").trim();
        if (baseUrl.isEmpty()) {
            status.setText("请先填写并保存服务器地址");
            return;
        }
        status.setText("正在采集近三个赛季的历史完赛数据…");
        executor.execute(() -> {
            HttpURLConnection connection = null;
            try {
                URL url = new URL(baseUrl + "/api/v1/history/sync");
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(15000);
                connection.setReadTimeout(180000);
                connection.setRequestMethod("POST");
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "application/json");
                connection.getOutputStream().write("{}".getBytes("UTF-8"));
                int code = connection.getResponseCode();
                java.io.InputStream stream = code >= 200 && code < 300
                    ? connection.getInputStream() : connection.getErrorStream();
                java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[8192];
                int n;
                while ((n = stream.read(buffer)) != -1) bytes.write(buffer, 0, n);
                String body = bytes.toString("UTF-8");
                if (code < 200 || code >= 300) throw new Exception("HTTP " + code + "：" + body);
                JSONObject response = new JSONObject(body);
                JSONObject history = response.optJSONObject("history");
                JSONObject sync = response.optJSONObject("sync");
                int total = history == null ? 0 : history.optInt("matches");
                int fetched = sync == null ? 0 : sync.optInt("matches_fetched");
                boolean reused = response.optBoolean("reused_recent_sync", false);
                String message = reused
                    ? "已读取最近一次自动采集结果：历史数据库累计 " + total + " 场"
                    : "历史数据采集完成：本次获取 " + fetched + " 场，数据库累计 " + total + " 场";
                runOnUiThread(() -> {
                    status.setText(message);
                    loadModelStats();
                });
            } catch (Exception e) {
                String message = e.getMessage();
                runOnUiThread(() -> {
                    status.setText("历史数据采集失败：" + message);
                    modelStatus.setText("未能确认历史赛果已更新。请检查服务器网络和数据源状态。");
                });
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
                JSONObject autoSync = history.optJSONObject("automatic_sync");
                if (autoSync != null) {
                    historyText += "\n自动采集状态：" + autoSync.optString("status", "未知") +
                        "\n采集来源：OpenFootball 公共数据";
                    if (autoSync.has("matches_fetched")) {
                        historyText += "\n最近采集：" + autoSync.optInt("matches_fetched") +
                            " 场，数据文件 " + autoSync.optInt("files_loaded") + " 个";
                    }
                    if (autoSync.has("error")) historyText += "\n采集提示：" + autoSync.optString("error");
                }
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


    private class ProbabilityChartView extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final String[] labels = {"主胜", "平局", "客胜"};
        private final int[] colors = {0xff19b98b, 0xffffbd59, 0xff6c9eff};
        private final double[] values = {0, 0, 0};

        ProbabilityChartView(android.content.Context context) { super(context); }

        void setProbabilities(double home, double draw, double away) {
            values[0] = clamp(home); values[1] = clamp(draw); values[2] = clamp(away);
            invalidate();
        }

        private double clamp(double value) {
            return Math.max(0, Math.min(1, value));
        }

        private float dp(float value) {
            return value * getResources().getDisplayMetrics().density;
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float left = dp(2), right = getWidth() - dp(2);
            paint.setColor(0xff9aabc4); paint.setTextSize(dp(11)); paint.setTypeface(Typeface.DEFAULT_BOLD);
            canvas.drawText("胜平负概率分布", left, dp(14), paint);
            float labelWidth = dp(36), valueWidth = dp(52);
            float barLeft = left + labelWidth, barRight = right - valueWidth;
            for (int i = 0; i < 3; i++) {
                float y = dp(35 + i * 29);
                paint.setColor(0xffdce6f4); paint.setTextSize(dp(12)); paint.setTypeface(Typeface.DEFAULT);
                canvas.drawText(labels[i], left, y + dp(4), paint);
                paint.setColor(0xff26354b);
                RectF track = new RectF(barLeft, y - dp(5), barRight, y + dp(5));
                canvas.drawRoundRect(track, dp(5), dp(5), paint);
                paint.setColor(colors[i]);
                RectF fill = new RectF(barLeft, y - dp(5),
                    barLeft + (barRight - barLeft) * (float) values[i], y + dp(5));
                canvas.drawRoundRect(fill, dp(5), dp(5), paint);
                paint.setColor(colors[i]); paint.setTextSize(dp(12)); paint.setTypeface(Typeface.DEFAULT_BOLD);
                paint.setTextAlign(Paint.Align.RIGHT);
                canvas.drawText(String.format(java.util.Locale.US, "%.1f%%", values[i] * 100), right, y + dp(4), paint);
                paint.setTextAlign(Paint.Align.LEFT);
            }
        }
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        refreshHandler.removeCallbacks(periodicRefresh);
        executor.shutdownNow();
    }
}
