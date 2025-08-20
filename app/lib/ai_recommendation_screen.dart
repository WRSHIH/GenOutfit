import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'dart:async'; // 引入 Future.delayed
import 'dart:developer' as developer; // 引入 logging
import 'dart:convert';
import 'package:http/http.dart' as http;
// 移除了 dart_jsonwebtoken 的導入，因為前端不再處理 JWT
import 'main.dart'; // 確保匯入 main.dart 以使用 OutfitNotifier 和 AuthNotifier
import 'widgets/outfit_card.dart'; // 確保匯入 OutfitCard
import 'dart:io'; // 解決方案：新增 dart:io 導入

// 解決方案：新增此類別以忽略 SSL 憑證錯誤 (在 main.dart 中也會使用)
class MyHttpOverrides extends HttpOverrides {
  @override
  HttpClient createHttpClient(SecurityContext? context) {
    return super.createHttpClient(context)
      ..badCertificateCallback =
          (X509Certificate cert, String host, int port) => true;
  }
}

class AiRecommendationScreen extends StatefulWidget {
  const AiRecommendationScreen({super.key});

  @override
  State<AiRecommendationScreen> createState() => _AiRecommendationScreenState();
}

class _AiRecommendationScreenState extends State<AiRecommendationScreen> {
  final TextEditingController _activityController = TextEditingController();
  List<Map<String, dynamic>> _aiRecommendations = [];
  String _selectedRecommendationId = '';
  bool _isLoading = false;
  String _overallSummary = '';
  bool _isProcessingTryOn = false; // 新增狀態：是否正在處理試穿圖片
  bool _canShowAI = false; // 新增狀態：AI 顯示按鈕是否可用
  bool _showTryOnOutfits = false; // 新增狀態：是否顯示包含試穿圖片的穿搭卡片

  // Fitroom API Key - 為了前端直接調用 Fitroom API 狀態查詢，暫時硬編碼
  // !!! 重要提醒: 在生產環境中，此密鑰應從安全的後端服務獲取，而非硬編碼在前端 !!!
  final String _fitroomApiKey =
      'd68741580c0a44919ef73ee5f2c6c828ed1a7f27eead1611bac705d8c01b370c'; // 替換為您實際的 Fitroom API Key

  @override
  void dispose() {
    _activityController.dispose();
    super.dispose();
  }

  // 獲取 Fitroom 試穿圖片的輔助函式
  Future<String?> _getFitroomTryOnImage(String tryOnStatusUrl) async {
    developer.log('正在查詢 Fitroom 試穿圖片狀態: $tryOnStatusUrl',
        name: 'FitRoom Try-On');

    int pollAttempts = 0;
    const int maxPollAttempts = 30; // 最大輪詢次數，避免無限循環
    const Duration pollInterval = Duration(seconds: 3); // 輪詢間隔

    try {
      while (pollAttempts < maxPollAttempts) {
        developer.log('輪詢中... 嘗試次數: $pollAttempts', name: 'FitRoom Try-On');
        final response = await http.get(
          Uri.parse(tryOnStatusUrl),
          headers: {
            'X-API-KEY': _fitroomApiKey,
          },
        );

        if (!mounted) {
          developer.log('Widget 已被卸載，停止輪詢。', name: 'FitRoom Try-On');
          return null;
        }

        developer.log('Fitroom 試穿圖片狀態回應: ${response.statusCode}',
            name: 'FitRoom Try-On');
        developer.log('Fitroom 試穿圖片狀態回應內容: ${utf8.decode(response.bodyBytes)}',
            name: 'FitRoom Try-On');

        if (response.statusCode == 200) {
          final jsonResponse = json.decode(utf8.decode(response.bodyBytes));
          if (jsonResponse['status'] == 'COMPLETED') {
            final downloadUrl = jsonResponse['download_signed_url'];
            if (downloadUrl != null) {
              developer.log('成功獲取試穿圖片 URL: $downloadUrl',
                  name: 'FitRoom Try-On');
              return downloadUrl;
            } else {
              developer.log('Fitroom 回應中沒有 download_signed_url。',
                  name: 'FitRoom Try-On');
              return null;
            }
          } else if (jsonResponse['status'] == 'FAILED') {
            developer.log('Fitroom 試穿任務失敗: ${jsonResponse['error'] ?? '未知錯誤'}',
                name: 'FitRoom Try-On');
            return null;
          }
        } else {
          developer.log('Fitroom API 回應錯誤，狀態碼: ${response.statusCode}',
              name: 'FitRoom Try-On');
          return null;
        }
        await Future.delayed(pollInterval);
        pollAttempts++;
      }
      developer.log('Fitroom 試穿圖片獲取超時。', name: 'FitRoom Try-On');
      return null;
    } catch (e) {
      developer.log('獲取 Fitroom 試穿圖片時發生錯誤: $e', name: 'FitRoom Try-On');
      return null;
    }
  }

  Future<void> _getAIRecommendations(String activity) async {
    if (activity.isEmpty) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('請輸入活動以獲得建議！')),
      );
      return;
    }

    setState(() {
      _isLoading = true;
      _aiRecommendations = [];
      _overallSummary = '';
      _selectedRecommendationId = '';
      _canShowAI = false;
      _showTryOnOutfits = false;
    });

    final authNotifier = Provider.of<AuthNotifier>(context, listen: false);
    final accessToken = authNotifier.accessToken;
    final authBaseUrl = authNotifier.baseUrl;

    if (accessToken == null || accessToken.isEmpty) {
      developer.log('[AI Recommendation] Access Token 為空，無法發送請求。',
          name: 'AI Recommendation');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('尚未登入，請先登入。')),
      );
      setState(() {
        _isLoading = false;
      });
      return;
    }

    developer.log('正在嘗試取得 AI 建議...', name: 'AI Recommendation');
    developer.log(
        '[AI Recommendation] URL: $authBaseUrl/api/recommendation/recommendation',
        name: 'AI Recommendation');

    try {
      final Map<String, dynamic> requestBody = {
        'user_query': activity,
        'need_try_on': true,
      };

      final response = await http.post(
        Uri.parse('$authBaseUrl/api/recommendation/recommendation'),
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'Authorization': 'Bearer $accessToken',
        },
        body: requestBody.entries
            .map((e) => '${e.key}=${Uri.encodeComponent(e.value.toString())}')
            .join('&'),
      );

      if (!mounted) return;

      if (response.statusCode == 200) {
        final jsonResponse = json.decode(utf8.decode(response.bodyBytes));

        if (jsonResponse['type'] == 'recommendation' &&
            jsonResponse['outfits'] != null) {
          final List<dynamic> outfitsData = jsonResponse['outfits'];
          List<Map<String, dynamic>> fetchedOutfits = [];

          for (var outfit in outfitsData) {
            String imageUrl = '';
            if (outfit['items'] != null &&
                outfit['items'] is List &&
                outfit['items'].isNotEmpty) {
              imageUrl = outfit['items'][0]['image_url'] ?? '';
            }

            if (imageUrl.startsWith('uploads/')) {
              imageUrl = '$authBaseUrl/$imageUrl';
            } else if (!imageUrl.startsWith('http://') &&
                !imageUrl.startsWith('https://')) {
              imageUrl = '$authBaseUrl/$imageUrl';
            }

            final String recommendationReason =
                outfit['recommendation_reason'] ?? '無穿搭名稱';

            fetchedOutfits.add({
              'outfit_id': outfit['outfit_id']?.toString() ?? 'no-id',
              'recommendation_reason': recommendationReason,
              'image_url': imageUrl,
              'items': outfit['items'] ?? [],
              'try_on_task_id': outfit['try_on_task_id'],
              'try_on_status_url': outfit['try_on_status_url'],
              'try_on_tokeen': outfit['try_on_tokeen'],
              'try_on_task_error_message': outfit['try_on_task_error_message'],
            });
          }

          setState(() {
            _overallSummary = jsonResponse['overall_summary'] ?? '無總結';
            _aiRecommendations = fetchedOutfits;
            if (_aiRecommendations.isNotEmpty) {
              _selectedRecommendationId = _aiRecommendations[0]['outfit_id'];
              _canShowAI = true;
            }
          });
          developer.log('[AI Recommendation] 成功獲取 AI 建議。',
              name: 'AI Recommendation');
        } else {
          developer.log('[AI Recommendation] API 回應格式不正確。',
              name: 'AI Recommendation');
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('API 回應格式不正確。')),
          );
        }
      } else {
        developer.log(
            '[AI Recommendation] Error status code: ${response.statusCode}',
            name: 'AI Recommendation');
        developer.log(
            '[AI Recommendation] Error response body: ${utf8.decode(response.bodyBytes)}',
            name: 'AI Recommendation');
        String errorMessage = '取得 AI 建議失敗，請檢查後端服務。';
        try {
          final errorJson = json.decode(utf8.decode(response.bodyBytes));
          if (errorJson['detail'] != null) {
            errorMessage = errorJson['detail'].toString();
          }
        } catch (e) {
          developer.log('解析錯誤回應失敗: $e', name: 'AI Recommendation');
        }
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text(
                  '取得 AI 建議失敗: $errorMessage (狀態碼: ${response.statusCode})')),
        );
      }
    } catch (e) {
      developer.log('[AI Recommendation] Error fetching AI recommendations: $e',
          name: 'AI Recommendation');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('連線失敗: $e')),
      );
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }

  // 新增函式：用於獲取並顯示試穿圖片
  Future<void> _fetchAndDisplayTryOnImages() async {
    developer.log('開始執行 _fetchAndDisplayTryOnImages...',
        name: 'AI Recommendation');
    setState(() {
      _isProcessingTryOn = true;
      _showTryOnOutfits = false; // 在處理前，先隱藏舊的試穿圖
    });

    List<Map<String, dynamic>> updatedOutfits = [];
    for (var outfit in _aiRecommendations) {
      developer.log('正在處理穿搭 ID: ${outfit['outfit_id']}',
          name: 'AI Recommendation');
      final String? tryOnStatusUrl = outfit['try_on_status_url'];
      String imageUrl = outfit['image_url'];

      if (tryOnStatusUrl != null && tryOnStatusUrl.isNotEmpty) {
        final String? tryOnImageUrl =
            await _getFitroomTryOnImage(tryOnStatusUrl);
        if (tryOnImageUrl != null && tryOnImageUrl.isNotEmpty) {
          developer.log('成功為穿搭 ${outfit['outfit_id']} 獲取試穿圖片。',
              name: 'AI Recommendation');
          imageUrl = tryOnImageUrl;
        } else {
          developer.log('無法為穿搭 ${outfit['outfit_id']} 獲取試穿圖片，將使用原始圖片。',
              name: 'AI Recommendation');
        }
      } else {
        developer.log('穿搭 ${outfit['outfit_id']} 無 tryOnStatusUrl，將使用原始圖片。',
            name: 'AI Recommendation');
      }
      updatedOutfits.add({
        ...outfit,
        'image_url': imageUrl,
      });
    }

    setState(() {
      _aiRecommendations = updatedOutfits;
      _isProcessingTryOn = false;
      _showTryOnOutfits = true; // 顯示穿搭卡片
    });
    developer.log('_fetchAndDisplayTryOnImages 執行完畢。',
        name: 'AI Recommendation');
  }

  // 此函式僅用於將選定的穿搭設為今日穿搭
  void _updateTodayOutfit(String outfitId) async {
    final outfitNotifier = Provider.of<OutfitNotifier>(context, listen: false);
    final authNotifier = Provider.of<AuthNotifier>(context, listen: false);
    final accessToken = authNotifier.accessToken;

    if (accessToken == null || accessToken.isEmpty) {
      developer.log('Access Token 為空，無法更新今日穿搭。', name: 'AI Recommendation');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('尚未登入，請先登入。')),
      );
      return;
    }

    final selectedOutfit = _aiRecommendations.firstWhereOrNull(
      (outfit) => outfit['outfit_id'] == outfitId,
    );

    if (selectedOutfit == null) {
      developer.log('未找到選定的穿搭。', name: 'AI Recommendation');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('未找到選定的穿搭。')),
      );
      return;
    }

    developer.log('正在嘗試更新今日穿搭...', name: 'AI Recommendation');
    developer.log('選擇的 outfitId: $outfitId', name: 'AI Recommendation');

    try {
      final response = await http.put(
        Uri.parse('${authNotifier.baseUrl}/api/user/today_outfit'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
        body: json.encode({'outfit_id': outfitId}),
      );

      if (!mounted) return;

      if (response.statusCode == 200) {
        developer.log('成功更新今日穿搭。', name: 'AI Recommendation');
        outfitNotifier
            .setOutfit(selectedOutfit); // 更新 OutfitNotifier 中的穿搭為包含試穿圖的資料
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('已將選擇的穿搭設為今日穿搭！'),
          ),
        );
      } else {
        developer.log('更新今日穿搭失敗，狀態碼: ${response.statusCode}',
            name: 'AI Recommendation');
        developer.log('錯誤回應: ${utf8.decode(response.bodyBytes)}',
            name: 'AI Recommendation');
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text('更新今日穿搭失敗，狀態碼: ${response.statusCode}，請檢查後端服務。')),
        );
      }
    } catch (e) {
      developer.log('更新今日穿搭時發生錯誤: $e', name: 'AI Recommendation');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('連線失敗: $e')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor:
          Theme.of(context).colorScheme.surface, // 修正: 使用 Theme 的 surface 色
      appBar: AppBar(
        title: const Text('AI 穿搭建議',
            style: TextStyle(color: Colors.black)), // 修正: 字體顏色改為黑色
        backgroundColor: Colors.transparent, // AppBar 背景透明
        elevation: 0,
        iconTheme: const IconThemeData(color: Colors.black), // 修正: 返回按鈕顏色改為黑色
      ),
      body: Container(
        decoration: const BoxDecoration(
          // 確保這裡使用您希望的背景圖
          image: DecorationImage(
            image: AssetImage(
                'assets/Black Modern Phone Wallpaper.jpg'), // 假設圖片路徑正確
            fit: BoxFit.cover,
          ),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            children: [
              // 輸入框和按鈕
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _activityController,
                      decoration: InputDecoration(
                        labelText: '輸入活動', // 提示活動內容
                        hintText: '例如：今天中午去台中要穿什麼', // 提示活動內容
                        labelStyle: const TextStyle(
                            color: Colors.black54), // 修正: label 字體顏色改為黑色
                        hintStyle: const TextStyle(
                            color: Colors.black38), // 修正: hint 字體顏色改為黑色
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: BorderSide.none,
                        ),
                        filled: true,
                        fillColor: Colors.white, // 修正: 輸入框背景色改為白色
                      ),
                      style: const TextStyle(
                          color: Colors.black), // 修正: 輸入文字顏色改為黑色
                      onSubmitted: _getAIRecommendations, // 按下 enter 觸發
                    ),
                  ),
                  const SizedBox(width: 8),
                  _isLoading
                      ? const CircularProgressIndicator(
                          color: Colors.black) // 修正: 加載指示器顏色改為黑色
                      : IconButton(
                          icon: const Icon(Icons.send,
                              color: Colors.black), // 修正: 發送按鈕顏色改為黑色
                          onPressed: () => _getAIRecommendations(
                            _activityController.text,
                          ),
                        ),
                ],
              ),
              const SizedBox(height: 16),
              // AI 建議列表
              Expanded(
                child: _isLoading
                    ? const Center(
                        child: CircularProgressIndicator(color: Colors.white))
                    : _aiRecommendations.isNotEmpty
                        ? ListView(
                            children: [
                              // 總結
                              Padding(
                                padding:
                                    const EdgeInsets.symmetric(vertical: 8.0),
                                child: Text(
                                  '整體建議: $_overallSummary',
                                  style: const TextStyle(
                                    fontSize: 16,
                                    fontWeight: FontWeight.bold,
                                    color: Colors.white,
                                  ),
                                ),
                              ),
                              // 穿搭卡片列表
                              if (_showTryOnOutfits)
                                ..._aiRecommendations.map((outfit) {
                                  return Padding(
                                    padding:
                                        const EdgeInsets.only(bottom: 16.0),
                                    child: OutfitCard(
                                      outfit: outfit, // 直接傳遞 outfit
                                      isSelected: _selectedRecommendationId ==
                                          outfit['outfit_id'],
                                      onTap: () {
                                        setState(() {
                                          _selectedRecommendationId =
                                              outfit['outfit_id'];
                                        });
                                      },
                                    ),
                                  );
                                }),
                            ],
                          )
                        : const Center(
                            child: Text(
                              '請輸入活動以獲得 AI 建議。',
                              style: TextStyle(color: Colors.white),
                            ),
                          ),
              ),
              // AI 顯示按鈕
              Padding(
                // 確保這個 Padding 永遠顯示
                padding: const EdgeInsets.only(top: 16.0),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    ElevatedButton(
                      // AI 顯示按鈕可點擊條件: 已經有建議，且沒有正在處理中
                      onPressed: _canShowAI && !_isProcessingTryOn
                          ? _fetchAndDisplayTryOnImages // 呼叫圖片獲取函式
                          : null,
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Theme.of(context).colorScheme.primary,
                        foregroundColor:
                            Theme.of(context).colorScheme.onPrimary,
                        padding: const EdgeInsets.symmetric(
                            horizontal: 48, vertical: 12),
                      ),
                      child: _isProcessingTryOn
                          ? const SizedBox(
                              height: 20,
                              width: 20,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : const Text('AI 顯示'), // 修正: 按鈕文字改為 AI 顯示
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

extension IterableExtension<E> on Iterable<E> {
  E? firstWhereOrNull(bool Function(E element) test) {
    for (var element in this) {
      if (test(element)) return element;
    }
    return null;
  }
}
