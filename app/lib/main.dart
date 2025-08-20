// 在文件頂部新增以下四個導入
import 'dart:io';
import 'dart:convert';
import 'package:sqflite/sqflite.dart';
import 'package:path_provider/path_provider.dart';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'dart:async'; // For Future.delayed
import 'dart:developer' as developer; // For logging
import 'package:http/http.dart' as http; // 引入 http 套件

// 引入登入頁面檔案
import 'login_screen.dart';
// 引入新的頁面檔案
import 'ai_camera_screen.dart';
import 'ai_recommendation_screen.dart';
import 'settings_page.dart';
import 'widgets/outfit_card.dart';
import 'fitroom_tryon_screen.dart';
// import 'history_screen.dart'; // 確保匯入正確的歷史頁面

// 解決方案：新增此類別以忽略 SSL 憑證錯誤
// class MyHttpOverrides extends HttpOverrides {
//   @override
//   HttpClient createHttpClient(SecurityContext? context) {
//     return super.createHttpClient(context)
//       ..badCertificateCallback =
//           (X509Certificate cert, String host, int port) => true;
//   }
// }
// --- 1. 狀態管理 (使用 ChangeNotifier 和 Provider) ---

// Auth 狀態
class AuthNotifier extends ChangeNotifier {
  // 修改 _user 以儲存更多使用者資訊，包括 token
  Map<String, dynamic>? _user;
  // 暫時將 BASE_URL 硬編碼在這裡
  // *** 請將這裡的 'YOUR_CURRENT_NGROK_URL' 替換為您目前有效的 ngrok URL，確保末尾有 '/' ***
  // 注意：這裡的 URL 結尾沒有斜線，因為後面的 API 路徑會直接拼接
  final String _baseUrl =
      'https://a34c67533407.ngrok-free.app'; // 從 .env 檔案中複製過來的 URL
  String? get accessToken => _user?['access_token'];
  String get baseUrl => _baseUrl;
  Map<String, dynamic>? get user => _user;

  void setUser(Map<String, dynamic>? newUser) {
    _user = newUser;
    developer.log('AuthNotifier: 使用者已設定為: $newUser', name: 'AuthNotifier');
    notifyListeners();
  }

  // 實際登入邏輯，呼叫後端 API
  Future<void> login(String email, String password) async {
    developer.log(
      'AuthNotifier: 嘗試登入 email: $email, password: $password',
      name: 'AuthNotifier',
    );

    final url = Uri.parse('$_baseUrl/api/auth/login');
    final Map<String, String> requestBody = {
      'username': email, // API 文件說明 username 欄位實際是 email
      'password': password,
      'grant_type': 'password', // API 文件要求
      'scope': '', // API 文件要求
      'client_id': '', // API 文件要求
      'client_secret': '', // API 文件要求
    };
    developer.log('AuthNotifier: 登入請求 URL: $url', name: 'AuthNotifier');
    developer.log(
        'AuthNotifier: 登入請求 Header: Content-Type: application/x-www-form-urlencoded',
        name: 'AuthNotifier');
    developer.log('AuthNotifier: 登入請求 Body: $requestBody',
        name: 'AuthNotifier');

    try {
      final response = await http
          .post(
            url,
            headers: const {
              // 添加 const
              'Content-Type':
                  'application/x-www-form-urlencoded', // FastAPI 預設的表單編碼
            },
            body: requestBody,
          )
          .timeout(const Duration(seconds: 10)); // 設定請求超時

      developer.log('AuthNotifier: 登入 API 回應狀態碼: ${response.statusCode}',
          name: 'AuthNotifier');
      developer.log('AuthNotifier: 登入 API 回應內容: ${response.body}',
          name: 'AuthNotifier');

      if (response.statusCode == 200) {
        final Map<String, dynamic> responseData = json.decode(response.body);
        // 從 responseData 中提取 access_token 和 refresh_token
        final String? accessToken = responseData['access_token'];
        final String? refreshToken = responseData['refresh_token'];
        final String? tokenType = responseData['token_type'];
        // 假設 API 會返回 username 或您可以從 email 中推斷
        final String? usernameFromApi = responseData['username'];
        // 假設 API 也會返回其他使用者資訊，例如 gender, birthday, city, nine_star
        final String? genderFromApi = responseData['gender'];
        final String? birthdayFromApi = responseData['birthday'];
        final String? cityFromApi = responseData['city'];
        final String? nineStarFromApi = responseData['nine_star'];

        if (accessToken != null && refreshToken != null) {
          setUser({
            'email': email,
            'username':
                usernameFromApi ?? email, // 如果 API 沒有返回 username，則使用 email
            'access_token': accessToken,
            'refresh_token': refreshToken,
            'token_type': tokenType ?? 'bearer', // 預設為 bearer
            'gender': genderFromApi,
            'birthday': birthdayFromApi,
            'city': cityFromApi,
            'nine_star': nineStarFromApi,
          });
          developer.log('AuthNotifier: 登入成功，使用者資訊已設定', name: 'AuthNotifier');
        } else {
          throw Exception('API 返回的 access_token 或 refresh_token 為空。');
        }
      } else {
        String errorMessage = '登入失敗，請檢查您的憑證。';
        try {
          final Map<String, dynamic> errorData = json.decode(response.body);
          errorMessage = errorData['detail'] ?? errorMessage;
        } catch (e) {
          errorMessage = '登入失敗：無法解析伺服器回應。';
        }
        developer.log(
            'AuthNotifier: 登入失敗: $errorMessage (狀態碼: ${response.statusCode})',
            name: 'AuthNotifier');
        throw Exception(errorMessage);
      }
    } on TimeoutException {
      developer.log('AuthNotifier: 登入請求超時', name: 'AuthNotifier');
      throw Exception('登入請求超時，請檢查您的網路連線或伺服器狀態。');
    } catch (e) {
      developer.log('AuthNotifier: 登入請求錯誤: $e', name: 'AuthNotifier');
      throw Exception('登入請求失敗: $e');
    }
  }

  // 實際註冊邏輯，呼叫後端 API
  Future<void> register(String email, String password,
      {String? username,
      String? birthday,
      String? gender,
      String? zodiacSign}) async {
    // 將 zodiacSign 改為 String?
    developer.log(
      'AuthNotifier: 嘗試註冊 email: $email, password: $password',
      name: 'AuthNotifier',
    );

    final url = Uri.parse('$_baseUrl/api/auth/register');
    final Map<String, String> body = {
      'email': email,
      'password': password,
    };
    if (username != null && username.isNotEmpty) body['username'] = username;
    if (birthday != null && birthday.isNotEmpty) body['birthday'] = birthday;
    if (gender != null && gender.isNotEmpty) body['gender'] = gender;
    if (zodiacSign != null && zodiacSign.isNotEmpty) {
      body['zodiac_sign'] = zodiacSign; // 直接使用 zodiacSign 字串
    }

    developer.log('AuthNotifier: 註冊請求 URL: $url', name: 'AuthNotifier');
    developer.log(
        'AuthNotifier: 註冊請求 Header: Content-Type: application/x-www-form-urlencoded',
        name: 'AuthNotifier');
    developer.log('AuthNotifier: 註冊請求 Body: $body', name: 'AuthNotifier');

    try {
      final response = await http
          .post(
            url,
            headers: const {
              // 添加 const
              'Content-Type':
                  'application/x-www-form-urlencoded', // FastAPI 預設的表單編碼
            },
            body: body,
          )
          .timeout(const Duration(seconds: 10)); // 設定請求超時

      developer.log('AuthNotifier: 註冊 API 回應狀態碼: ${response.statusCode}',
          name: 'AuthNotifier');
      developer.log('AuthNotifier: 註冊 API 回應內容: ${response.body}',
          name: 'AuthNotifier');

      if (response.statusCode == 200) {
        developer.log('AuthNotifier: 註冊成功: ${response.body}',
            name: 'AuthNotifier');
      } else {
        String errorMessage = '註冊失敗，請稍後再試。';
        try {
          final Map<String, dynamic> errorData = json.decode(response.body);
          errorMessage = errorData['detail'] ?? errorMessage;
        } catch (e) {
          errorMessage = '註冊失敗：無法解析伺服器回應。';
        }
        developer.log(
            'AuthNotifier: 註冊失敗: $errorMessage (狀態碼: ${response.statusCode})',
            name: 'AuthNotifier');
        throw Exception(errorMessage);
      }
    } on TimeoutException {
      developer.log('AuthNotifier: 註冊請求超時', name: 'AuthNotifier');
      throw Exception('註冊請求超時，請檢查您的網路連線或伺服器狀態。');
    } catch (e) {
      developer.log('AuthNotifier: 註冊請求錯誤: $e', name: 'AuthNotifier');
      throw Exception('註冊請求失敗: $e');
    }
  }

  // 新增：更新使用者資料的方法
  Future<void> updateProfile(Map<String, dynamic> userData) async {
    developer.log('AuthNotifier: 嘗試更新使用者資料: $userData', name: 'AuthNotifier');

    // !!! 修正點 1: API 端點改為 /api/user/profile !!!
    final url = Uri.parse('$_baseUrl/api/user/profile');
    final String? accessToken = _user?['access_token'];

    if (accessToken == null) {
      throw Exception('AuthNotifier: 無法更新使用者資料，因為沒有 access token。請重新登入。');
    }

    // 將要發送的資料轉換為 String? 的 Map，以符合 application/x-www-form-urlencoded 格式
    final Map<String, String> bodyToSend = {};
    userData.forEach((key, value) {
      if (key != 'access_token' &&
          key != 'refresh_token' &&
          key != 'token_type' &&
          value != null) {
        bodyToSend[key] = value.toString(); // 將所有值轉換為字串
      }
    });

    developer.log('AuthNotifier: 更新資料請求 URL: $url', name: 'AuthNotifier');
    developer.log(
        'AuthNotifier: 更新資料請求 Header: Authorization: Bearer $accessToken, Content-Type: application/x-www-form-urlencoded',
        name: 'AuthNotifier');
    developer.log('AuthNotifier: 更新資料請求 Body: $bodyToSend',
        name: 'AuthNotifier');

    try {
      // !!! 修正點 2: 使用 PATCH 方法 !!!
      final response = await http
          .patch(
            url,
            headers: {
              'Authorization': 'Bearer $accessToken',
              // !!! 修正點 3: Content-Type 改為 application/x-www-form-urlencoded !!!
              'Content-Type': 'application/x-www-form-urlencoded',
            },
            // !!! 修正點 4: body 直接傳遞 Map，因為 Content-Type 是 application/x-www-form-urlencoded !!!
            body: bodyToSend,
          )
          .timeout(const Duration(seconds: 10)); // 設定請求超時

      developer.log('AuthNotifier: 更新資料 API 回應狀態碼: ${response.statusCode}',
          name: 'AuthNotifier');
      developer.log('AuthNotifier: 更新資料 API 回應內容: ${response.body}',
          name: 'AuthNotifier');

      if (response.statusCode == 200) {
        final Map<String, dynamic> responseData = json.decode(response.body);
        // 更新本地使用者狀態，確保保留 token
        setUser({
          ..._user!, // 保留現有的 token 資訊
          ...responseData, // 合併 API 返回的更新資料
        });
        developer.log('AuthNotifier: 使用者資料更新成功', name: 'AuthNotifier');
      } else {
        String errorMessage = '更新使用者資料失敗。';
        try {
          final Map<String, dynamic> errorData = json.decode(response.body);
          errorMessage = errorData['detail'] ?? errorMessage;
        } catch (e) {
          errorMessage = '更新使用者資料失敗：無法解析伺服器回應。';
        }
        developer.log(
            'AuthNotifier: 更新使用者資料失敗: $errorMessage (狀態碼: ${response.statusCode})',
            name: 'AuthNotifier');
        throw Exception(errorMessage);
      }
    } on TimeoutException {
      developer.log('AuthNotifier: 更新資料請求超時', name: 'AuthNotifier');
      throw Exception('更新使用者資料請求超時，請檢查您的網路連線或伺服器狀態。');
    } catch (e) {
      developer.log('AuthNotifier: 更新資料請求錯誤: $e', name: 'AuthNotifier');
      throw Exception('更新使用者資料請求失敗: $e');
    }
  }

  // 模擬登出
  Future<void> logout() async {
    // 在實際應用中，這裡可能需要呼叫後端 API 來使 token 失效
    await Future.delayed(const Duration(seconds: 1)); // 添加 const
    setUser(null);
  }
}

// 這是新增的 DatabaseHelper 類別，用於處理 SQLite 資料庫操作
class DatabaseHelper {
  static Database? _database;
  static const String tableName = 'history';

  Future<Database> get database async {
    if (_database != null) return _database!;
    _database = await _initDB();
    return _database!;
  }

  Future<Database> _initDB() async {
    final documentsDirectory = await getApplicationDocumentsDirectory();
    final path = '${documentsDirectory.path}history.db';
    return await openDatabase(
      path,
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE $tableName(
            id TEXT PRIMARY KEY,
            title TEXT,
            description TEXT,
            image TEXT,
            date TEXT
          )
        ''');
      },
    );
  }

  Future<void> insertOutfit(Map<String, dynamic> outfit) async {
    final db = await database;
    await db.insert(
      tableName,
      outfit,
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<List<Map<String, dynamic>>> getHistory() async {
    final db = await database;
    final List<Map<String, dynamic>> maps =
        await db.query(tableName, orderBy: "date DESC");
    return maps;
  }
}

// OutfitNotifier 歷史紀錄狀態管理
class OutfitNotifier extends ChangeNotifier {
  Map<String, dynamic>? _currentOutfit;
  final List<Map<String, dynamic>> _history = []; // 修正：將 _history 設為 final
  final DatabaseHelper _dbHelper = DatabaseHelper();

  OutfitNotifier();

  // 修正：提供公共的 getter
  Map<String, dynamic>? get currentOutfit => _currentOutfit;
  List<Map<String, dynamic>> get history => _history;

  Future<void> loadHistory() async {
    _history.clear(); // 載入前先清空舊數據
    final loadedHistory = await _dbHelper.getHistory();
    _history.addAll(loadedHistory); // 將新數據加入
    developer.log('從 SQLite 資料庫載入歷史紀錄。', name: 'OutfitNotifier');
    notifyListeners();
  }

  void setOutfit(Map<String, dynamic> newOutfit) {
    _currentOutfit = newOutfit;
    final String outfitId = 'rec_${DateTime.now().microsecondsSinceEpoch}';
    final String date = DateTime.now().toIso8601String().substring(0, 10);

    final outfitToSave = {
      'id': outfitId,
      'date': date,
      'title': newOutfit['title'] ?? '',
      'description': newOutfit['description'] ?? '',
      'image': newOutfit['image'] ?? '',
    };

    _history.insert(0, outfitToSave);
    _saveToDatabase(outfitToSave);
    developer.log('OutfitNotifier: 當前穿搭已設定為: $newOutfit',
        name: 'OutfitNotifier');
    notifyListeners();
  }

  Future<void> _saveToDatabase(Map<String, dynamic> outfit) async {
    try {
      await _dbHelper.insertOutfit(outfit);
      developer.log('OutfitNotifier: 歷史紀錄已成功存入 SQLite。',
          name: 'OutfitNotifier');
    } catch (e) {
      developer.log('OutfitNotifier: 存入 SQLite 失敗: $e', name: 'OutfitNotifier');
    }
  }
}

// 幸運色狀態
class LuckyColorNotifier extends ChangeNotifier {
  Color _luckyColor = Colors.grey;

  Color get luckyColor => _luckyColor;

  void setLuckyColor(Color newColor) {
    _luckyColor = newColor;
    developer.log('LuckyColorNotifier: 幸運色已設定為: $newColor',
        name: 'LuckyColorNotifier');
    notifyListeners();
  }
}

// --- 2. 主應用程式進入點 ---

Future<void> main() async {
  // 新增一個日誌點，用於確認應用程式是否成功進入 main 函數
  developer.log('App: 應用程式開始初始化', name: 'AppInit');

  // 確保 Flutter Widgets 已經初始化
  WidgetsFlutterBinding.ensureInitialized();
  // 暫時不載入 .env 檔案
  // await dotenv.load(fileName: ".env");
  // 解決方案：新增此行以忽略 SSL 憑證錯誤，僅限開發時使用
  // HttpOverrides.global = MyHttpOverrides();
  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => AuthNotifier()),
        ChangeNotifierProvider(create: (_) => OutfitNotifier()),
        ChangeNotifierProvider(create: (_) => LuckyColorNotifier()),
      ],
      child: const MyApp(), // 添加 const
    ),
  );
}

class MyApp extends StatelessWidget {
  const MyApp({super.key}); // 添加 const

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthNotifier>(
      builder:
          (BuildContext context, AuthNotifier authNotifier, Widget? child) {
        // 添加 BuildContext, AuthNotifier, Widget? 的類型
        return MaterialApp(
          title: '穿搭指南',
          theme: ThemeData(
            colorScheme: ColorScheme.fromSeed(seedColor: Colors.deepPurple),
            useMaterial3: true,
          ),
          home: authNotifier.user == null
              ? const LoginScreen() // 確保指向獨立的 LoginScreen，添加 const
              : const MainScreen(), // 添加 const
        );
      },
    );
  }
}

// --- 3. 登入後的主畫面 ---

class MainScreen extends StatefulWidget {
  const MainScreen({super.key}); // 添加 const

  @override
  State<MainScreen> createState() => _MainScreenState();
}

class _MainScreenState extends State<MainScreen> {
  // 將初始選取索引改為 0 (原來的 AI 建議)
  int _selectedIndex = 0;

  // 頁面清單 (已移除 HomeScreen)
  static const List<Widget> _widgetOptions = <Widget>[
    // 添加 const
    AiRecommendationScreen(), // AI 穿搭建議 (索引 0)
    AICameraScreen(), // AI 相機 (索引 1)
    FitRoomTryOnScreen(), // 試穿 (索引 2)
    SettingsPage(), // 設定頁面 (索引 3)
  ];

  void _onItemTapped(int index) {
    setState(() {
      _selectedIndex = index;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('穿搭指南'), // 添加 const
        backgroundColor: Theme.of(context).colorScheme.inversePrimary,
        actions: [
          IconButton(
            icon: const Icon(Icons.logout), // 添加 const
            onPressed: () {
              Provider.of<AuthNotifier>(context, listen: false).logout();
            },
          ),
        ],
      ),
      body: Center(
        child: _widgetOptions.elementAt(_selectedIndex),
      ),
      bottomNavigationBar: BottomNavigationBar(
        // 移除首頁按鈕
        items: const <BottomNavigationBarItem>[
          // 添加 const
          BottomNavigationBarItem(
            icon: Icon(Icons.star), // 添加 const
            label: 'AI 建議',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.camera_alt), // 添加 const
            label: 'AI 相機',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.history), // 添加 const
            label: '試穿',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.settings), // 添加 const
            label: '設定',
          ),
        ],
        currentIndex: _selectedIndex,
        selectedItemColor: Theme.of(context).colorScheme.primary,
        unselectedItemColor: Colors.grey,
        onTap: _onItemTapped,
        type: BottomNavigationBarType.fixed, // 確保所有項目都可見

        // 調整按鈕大小和高度
        iconSize: 36, // 將圖示大小增加約 1.5 倍 (原始 Material 預設約 24)
        selectedFontSize: 16, // 選取時的文字大小
        unselectedFontSize: 14, // 未選取時的文字大小
        // 調整 BottomNavigationBar 的高度，確保有足夠空間顯示更大的圖示和文字
        // 預設高度約為 56，增加 1.5 倍後可以設為 84 左右
        // 如果需要更精確的控制，可以考慮自定義 BottomAppBar 或使用 Row+Expanded 的組合
        showSelectedLabels: true, // 顯示選取的標籤
        showUnselectedLabels: true, // 顯示未選取的標籤
      ),
    );
  }
}

// --- 4. 各個頁面的 Widget ---

// 首頁 (保留其定義，但已從導航欄移除)
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key}); // 添加 const

  @override
  Widget build(BuildContext context) {
    final outfitNotifier = Provider.of<OutfitNotifier>(context);
    final currentOutfit = outfitNotifier.currentOutfit;

    // 將背景圖片設定為 "Black Modern Phone Wallpaper.jpg"
    return Container(
      decoration: const BoxDecoration(
        // 添加 const
        image: DecorationImage(
          image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
          fit: BoxFit.cover,
        ),
      ),
      child: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (currentOutfit != null)
              OutfitCard(outfit: currentOutfit)
            else
              const Text('請透過 AI 建議或歷史紀錄設定今日穿搭', // 添加 const
                  style: TextStyle(
                      color: Colors.white,
                      fontSize: 18,
                      fontWeight: FontWeight.bold)),
          ],
        ),
      ),
    );
  }
}

// // AI 穿搭建議頁面
// class AiRecommendationScreen extends StatefulWidget {
//   const AiRecommendationScreen({super.key}); // 添加 const

//   @override
//   State<AiRecommendationScreen> createState() => _AiRecommendationScreenState();
// }

// class _AiRecommendationScreenState extends State<AiRecommendationScreen> {
//   final TextEditingController _activityController = TextEditingController();
//   List<Map<String, dynamic>> aiRecommendations = const []; // 添加 const
//   String _selectedRecommendation = '';
//   bool _isLoading = false;

//   @override
//   void dispose() {
//     _activityController.dispose(); // 確保控制器被釋放
//     super.dispose();
//   }

//   // 模擬從 AI 服務獲取建議
//   Future<void> _getAIRecommendations(String activity) async {
//     if (activity.isEmpty) {
//       ScaffoldMessenger.of(context).showSnackBar(
//         const SnackBar(content: Text('請輸入活動以獲得建議！')), // 添加 const
//       );
//       return;
//     }

//     setState(() {
//       _isLoading = true;
//       _selectedRecommendation = '';
//     });

//     try {
//       await Future.delayed(const Duration(seconds: 2)); // 添加 const

//       // 在 await 呼叫之後，檢查 Widget 是否仍然掛載
//       if (!mounted) return;

//       final List<Map<String, dynamic>> generatedRecommendations = [
//         {
//           'id': 'rec1',
//           'date': '2024-07-30',
//           'activity': activity,
//           'title': '休閒$activity 穿搭',
//           'description': '舒適的T恤和牛仔褲，搭配運動鞋。',
//           'image': 'https://placehold.co/600x400/000000/FFFFFF?text=Outfit+1',
//         },
//         {
//           'id': 'rec2',
//           'date': '2024-07-30',
//           'activity': activity,
//           'title': '時尚$activity 穿搭',
//           'description': '俐落的襯衫與卡其褲，搭配皮鞋。',
//           'image': 'https://placehold.co/600x400/000000/FFFFFF?text=Outfit+2',
//         },
//         {
//           'id': 'rec3',
//           'date': '2024-07-30',
//           'activity': activity,
//           'title': '正式$activity 穿搭',
//           'description': '西裝外套與長褲，搭配正裝鞋。',
//           'image': 'https://placehold.co/600x400/000000/FFFFFF?text=Outfit+3',
//         },
//       ];
//       setState(() {
//         aiRecommendations = generatedRecommendations;
//       });
//     } catch (e) {
//       developer.log('AiRecommendationScreen: 獲取 AI 建議失敗: $e',
//           name: 'AiRecommendationScreen');
//       // 在 await 呼叫之後，檢查 Widget 是否仍然掛載
//       if (!mounted) return;
//       ScaffoldMessenger.of(context).showSnackBar(
//         const SnackBar(
//           // 添加 const
//           content: Text('獲取建議時發生錯誤。'),
//         ),
//       );
//     } finally {
//       setState(() {
//         _isLoading = false;
//       });
//     }
//   }

//   @override
//   Widget build(BuildContext context) {
//     final outfitNotifier = Provider.of<OutfitNotifier>(context);
//     // 包裹在 Container 中以設定背景圖片
//     return Container(
//       decoration: const BoxDecoration(
//         image: DecorationImage(
//           image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
//           fit: BoxFit.cover,
//         ),
//       ),
//       child: Padding(
//         padding: const EdgeInsets.all(16.0), // 添加 const
//         child: Column(
//           children: [
//             TextField(
//               controller: _activityController,
//               decoration: InputDecoration(
//                 labelText: '請輸入活動或場合',
//                 border: const OutlineInputBorder(), // 添加 const
//                 suffixIcon: IconButton(
//                   icon: const Icon(Icons.search), // 添加 const
//                   onPressed: () =>
//                       _getAIRecommendations(_activityController.text),
//                 ),
//               ),
//               onSubmitted: _getAIRecommendations,
//             ),
//             const SizedBox(height: 16), // 添加 const
//             _isLoading
//                 ? const CircularProgressIndicator() // 添加 const
//                 : aiRecommendations.isNotEmpty
//                     ? Expanded(
//                         child: Column(
//                           children: [
//                             const Text('AI 推薦穿搭：', // 添加 const
//                                 style: TextStyle(
//                                     fontSize: 18,
//                                     fontWeight: FontWeight.bold,
//                                     color: Colors.white)), // 調整文字顏色以配合背景
//                             const SizedBox(height: 16), // 添加 const
//                             Expanded(
//                               child: ListView.builder(
//                                 itemCount: aiRecommendations.length,
//                                 itemBuilder: (context, index) {
//                                   final recommendation =
//                                       aiRecommendations[index];
//                                   final id = recommendation['id'];
//                                   return GestureDetector(
//                                     onTap: () {
//                                       setState(() {
//                                         _selectedRecommendation = id;
//                                       });
//                                     },
//                                     child: Card(
//                                       color: _selectedRecommendation == id
//                                           ? Colors.deepPurple.shade100
//                                           : null,
//                                       margin: const EdgeInsets.only(
//                                           bottom: 16), // 添加 const
//                                       child: Padding(
//                                         padding: const EdgeInsets.all(
//                                             8.0), // 添加 const
//                                         child: Column(
//                                           crossAxisAlignment:
//                                               CrossAxisAlignment.start,
//                                           children: [
//                                             Image.network(
//                                               recommendation['image'],
//                                               height: 150,
//                                               width: double.infinity,
//                                               fit: BoxFit.cover,
//                                             ),
//                                             const SizedBox(
//                                                 height: 8), // 添加 const
//                                             Text(
//                                               recommendation['title'],
//                                               style: const TextStyle(
//                                                   // 添加 const
//                                                   fontSize: 16,
//                                                   fontWeight: FontWeight.bold),
//                                             ),
//                                             Text(recommendation['description']),
//                                           ],
//                                         ),
//                                       ),
//                                     ),
//                                   );
//                                 },
//                               ),
//                             ),
//                             const SizedBox(height: 24), // 添加 const
//                             ElevatedButton(
//                               onPressed: _selectedRecommendation.isNotEmpty
//                                   ? () {
//                                       final selected =
//                                           aiRecommendations.firstWhere((rec) =>
//                                               rec['id'] ==
//                                               _selectedRecommendation);
//                                       outfitNotifier.setOutfit(selected);
//                                       ScaffoldMessenger.of(context)
//                                           .showSnackBar(
//                                         const SnackBar(
//                                           // 添加 const
//                                           content: Text(
//                                               '已將選擇的穿搭設為今日穿搭！'), // 添加 const
//                                         ),
//                                       );
//                                     }
//                                   : null,
//                               style: ElevatedButton.styleFrom(
//                                 backgroundColor:
//                                     Theme.of(context).colorScheme.primary,
//                                 foregroundColor:
//                                     Theme.of(context).colorScheme.onPrimary,
//                                 padding: const EdgeInsets.symmetric(
//                                     // 添加 const
//                                     horizontal: 48,
//                                     vertical: 12),
//                               ),
//                               child: const Text('確認顯示'), // 添加 const
//                             ),
//                           ],
//                         ),
//                       )
//                     : const Center(
//                         // 添加 const
//                         child: Text('請輸入活動以獲得 AI 建議。',
//                             style:
//                                 TextStyle(color: Colors.white)), // 調整文字顏色以配合背景
//                       ),
//           ],
//         ),
//       ),
//     );
//   }
// }

// 歷史紀錄頁面
// class HistoryScreen extends StatelessWidget {
//   const HistoryScreen({super.key}); // 添加 const

//   @override
//   Widget build(BuildContext context) {
//     final history = Provider.of<OutfitNotifier>(context).history;
//     // 包裹在 Container 中以設定背景圖片
//     return Container(
//       decoration: const BoxDecoration(
//         image: DecorationImage(
//           image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
//           fit: BoxFit.cover,
//         ),
//       ),
//       child: Padding(
//         padding: const EdgeInsets.all(16.0), // 添加 const
//         child: Column(
//           crossAxisAlignment: CrossAxisAlignment.start,
//           children: [
//             Text(
//               '歷史穿搭紀錄',
//               style: Theme.of(context)
//                   .textTheme
//                   .headlineMedium!
//                   .copyWith(color: Colors.white), // 調整文字顏色以配合背景
//             ),
//             const SizedBox(height: 16), // 添加 const
//             Expanded(
//               child: history.isEmpty
//                   ? const Center(
//                       child: Text('還沒有歷史穿搭紀錄',
//                           style: TextStyle(color: Colors.white))) // 調整文字顏色以配合背景
//                   : ListView.builder(
//                       itemCount: history.length,
//                       itemBuilder: (context, index) {
//                         final outfit = history[index];
//                         return Padding(
//                           padding:
//                               const EdgeInsets.only(bottom: 16.0), // 添加 const
//                           child: OutfitCard(outfit: outfit), // 添加 const
//                         );
//                       },
//                     ),
//             ),
//           ],
//         ),
//       ),
//     );
//   }
// }

// 幸運色頁面 (已移除)
// 這個頁面已從導航列中移除，但保留了原始程式碼，以供參考。
class LuckyColorScreen extends StatelessWidget {
  const LuckyColorScreen({super.key}); // 添加 const

  @override
  Widget build(BuildContext context) {
    return const Center(
      // 添加 const
      child: Text('幸運色頁面', style: TextStyle(fontSize: 24)), // 添加 const
    );
  }
}

// 天氣頁面 (已移除)
// 這個頁面已從導航列中移除，但保留了原始程式碼，以供參考。
class WeatherScreen extends StatelessWidget {
  const WeatherScreen({super.key}); // 添加 const

  @override
  Widget build(BuildContext context) {
    return const Center(
      // 添加 const
      child: Text('天氣頁面', style: TextStyle(fontSize: 24)), // 添加 const
    );
  }
}
