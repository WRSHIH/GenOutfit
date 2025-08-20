import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:intl/intl.dart'; // 引入 intl 套件，用於日期格式化
import 'dart:developer' as developer;
import 'dart:convert'; // 引入 json 處理
import 'package:http/http.dart' as http; // 引入 http 套件

// 引入 main.dart 中的狀態管理
import 'main.dart';

// 設定頁面，包含個人資訊輸入表單
class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key});

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  final _formKey = GlobalKey<FormState>();
  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _nameController = TextEditingController();
  String? _gender;
  DateTime? _birthDate;
  String? _exclusiveNineStar;

  // 模擬九星列表
  final List<String> nineStars = [
    '一白水星',
    '二黑土星',
    '三碧木星',
    '四綠木星',
    '五黃土星',
    '六白金星',
    '七赤金星',
    '八白土星',
    '九紫火星'
  ];

  @override
  void initState() {
    super.initState();
    final user = Provider.of<AuthNotifier>(context, listen: false).user;
    if (user != null) {
      _emailController.text = user['email'] ?? '';
      _nameController.text = user['username'] ?? '';
      
      // 從後端讀取英文性別，並轉換回中文顯示
      if (user['gender'] == 'male') {
        _gender = '男';
      } else if (user['gender'] == 'female') {
        _gender = '女';
      } else {
        _gender = user['gender']; // 如果有其他值，保留原樣
      }

      if (user['birthday'] != null) {
        try {
          if (user['birthday'] is String) {
            _birthDate = DateTime.parse(user['birthday']);
          } else {
            developer.log('SettingsPage: 生日日期格式不正確，預期 String，實際為 ${user['birthday'].runtimeType}', name: 'SettingsPage');
          }
        } catch (e) {
          developer.log('SettingsPage: 無法解析生日日期: ${user['birthday']} - $e',
              name: 'SettingsPage');
        }
      }

      // 從後端回傳的 zodiac_sign_9 (int) 轉換回顯示的中文九星 (String)
      if (user['zodiac_sign_9'] != null && user['zodiac_sign_9'] is int) {
        int zodiacIndex = user['zodiac_sign_9'] - 1; // 轉換為 0-8 索引
        if (zodiacIndex >= 0 && zodiacIndex < nineStars.length) {
          _exclusiveNineStar = nineStars[zodiacIndex];
        } else {
          developer.log('SettingsPage: 無效的 zodiac_sign_9 值: ${user['zodiac_sign_9']}', name: 'SettingsPage');
        }
      } else if (user['zodiac_sign_9'] != null) {
        developer.log('SettingsPage: zodiac_sign_9 格式不正確，預期 int，實際為 ${user['zodiac_sign_9'].runtimeType}', name: 'SettingsPage');
      }
    }
  }

  @override
  void dispose() {
    _emailController.dispose();
    _nameController.dispose();
    super.dispose();
  }

  Future<void> _selectBirthDate(BuildContext context) async {
    final DateTime? picked = await showDatePicker(
      context: context,
      initialDate: _birthDate ?? DateTime.now(),
      firstDate: DateTime(1900),
      lastDate: DateTime.now(),
      builder: (BuildContext context, Widget? child) {
        return Theme(
          // 確保 DatePicker 的主題顏色正確
          data: ThemeData.light().copyWith(
            colorScheme: ColorScheme.light(
              primary: Theme.of(context).colorScheme.primary, // 您應用程式的主色
              onPrimary: Theme.of(context).colorScheme.onPrimary,
              surface: Theme.of(context).colorScheme.surface,
              onSurface: Colors.black, // 日期選擇器文字顏色
            ),
            dialogBackgroundColor: Colors.white,
          ),
          child: child!,
        );
      },
    );
    if (picked != null && picked != _birthDate) {
      setState(() {
        _birthDate = picked;
      });
    }
  }

  Future<void> _submitForm() async {
    if (_formKey.currentState!.validate()) {
      _formKey.currentState!.save();
      developer.log('SettingsPage: 表單驗證通過，嘗試提交資料。', name: 'SettingsPage');

      final authNotifier = Provider.of<AuthNotifier>(context, listen: false);
      final accessToken = authNotifier.accessToken;
      final baseUrl = authNotifier.baseUrl; // 從 AuthNotifier 獲取 baseUrl

      if (accessToken == null || accessToken.isEmpty) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('尚未登入，請先登入。')),
        );
        return;
      }

      // 性別轉換：將中文性別轉換為後端期望的英文性別
      String? genderValueToSend;
      if (_gender == '男') {
        genderValueToSend = 'male';
      } else if (_gender == '女') {
        genderValueToSend = 'female';
      } else {
        genderValueToSend = null; // 後端只接受 'male' 或 'female'，其他值傳送 null
      }

      // 將中文九星轉換為後端期望的 1-9 整數
      int? zodiacSignValue;
      if (_exclusiveNineStar != null) {
        final index = nineStars.indexOf(_exclusiveNineStar!);
        if (index != -1) {
          zodiacSignValue = index + 1; // 轉換為 1-9
        }
      }

      final Map<String, dynamic> userData = {
        'username': _nameController.text.isNotEmpty ? _nameController.text : null,
        'gender': genderValueToSend, // 使用轉換後的性別值
        'birthday': _birthDate != null
            ? DateFormat('yyyy-MM-dd').format(_birthDate!)
            : null,
        'zodiac_sign_9': zodiacSignValue, // 使用正確的鍵名和整數值
      };

      // 移除值為 null 的鍵，以符合 FastAPI 的 optional 參數行為
      userData.removeWhere((key, value) => value == null);

      try {
        developer.log('SettingsPage: 準備更新使用者資料，發送數據: $userData', name: 'SettingsPage');
        developer.log('SettingsPage: Request URL: $baseUrl/api/user/profile', name: 'SettingsPage');

        // 手動構建 application/x-www-form-urlencoded 的 body
        final String encodedBody = userData.entries
            .map((e) => '${e.key}=${Uri.encodeComponent(e.value.toString())}')
            .join('&');

        final response = await http.patch(
          Uri.parse('$baseUrl/api/user/profile'), // PATCH 方法
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Authorization': 'Bearer $accessToken',
          },
          body: encodedBody,
        );

        developer.log('SettingsPage: 更新使用者資料回應狀態碼: ${response.statusCode}', name: 'SettingsPage');
        developer.log('SettingsPage: 更新使用者資料回應內容: ${utf8.decode(response.bodyBytes)}', name: 'SettingsPage');

        if (!mounted) return; // 檢查 mounted 狀態

        if (response.statusCode == 200) {
          // 成功回應，解析並更新 AuthNotifier 中的用戶資料
          // 假設後端回傳的 responseData 是完整或部分更新後的用戶資訊
          final Map<String, dynamic> responseData = json.decode(utf8.decode(response.bodyBytes));
          
          // 由於後端回傳的可能是英文性別，需要再轉換回中文以便 AuthNotifier 和 UI 顯示
          // 這裡假設 AuthNotifier 的 user 結構與後端回傳的一致
          if (responseData['gender'] == 'male') {
            responseData['gender'] = '男';
          } else if (responseData['gender'] == 'female') {
            responseData['gender'] = '女';
          }
          // 同理，如果 zodiac_sign_9 返回的是 int，AuthNotifier 可能需要儲存 int
          // 如果 AuthNotifier 期望的是中文九星，則需要在這裡轉換
          // 但通常狀態管理應該儲存原始資料，UI 負責轉換顯示
          // 這裡保持 zodiac_sign_9 為 int
          
          authNotifier.setUser(responseData); // 更新 AuthNotifier 中的用戶資料
          
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('個人資訊已成功儲存！')),
          );
          developer.log('SettingsPage: 個人資訊儲存成功。', name: 'SettingsPage');
        } else {
          // 處理錯誤回應
          String errorMessage = '更新使用者資料失敗，請檢查後端服務。';
          try {
            final errorJson = json.decode(utf8.decode(response.bodyBytes));
            if (errorJson['detail'] != null) {
              if (errorJson['detail'] is List && errorJson['detail'].isNotEmpty) {
                // 取第一個錯誤訊息
                errorMessage = errorJson['detail'][0]['msg'] ?? errorMessage;
              } else if (errorJson['detail'] is String) {
                errorMessage = errorJson['detail'];
              }
            }
          } catch (e) {
            developer.log('SettingsPage: 解析錯誤回應失敗: $e', name: 'SettingsPage');
            errorMessage = '無法解析伺服器錯誤回應';
          }
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text('更新使用者請求失敗: $errorMessage (狀態碼: ${response.statusCode})'),
              backgroundColor: Colors.red,
            ),
          );
          developer.log('SettingsPage: 個人資訊儲存失敗: $errorMessage', name: 'SettingsPage');
        }
      } catch (e) {
        developer.log('SettingsPage: 更新使用者資料時發生錯誤: $e', name: 'SettingsPage');
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('更新使用者請求失敗; exception: ${e.toString()}'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } else {
      developer.log('SettingsPage: 表單驗證失敗。', name: 'SettingsPage');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold( // 外層 Scaffold
      appBar: AppBar(
        title: const Text('個人資訊設定', style: TextStyle(color: Colors.white)),
        backgroundColor: Colors.transparent,
        elevation: 0,
        iconTheme: const IconThemeData(color: Colors.white),
      ),
      body: Container(
        decoration: const BoxDecoration(
          image: DecorationImage(
            image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
            fit: BoxFit.cover,
          ),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Form(
            key: _formKey,
            child: ListView(
              // 使用 ListView 以便內容滾動
              children: [
                Text(
                  '個人資訊設定',
                  style: Theme.of(context)
                      .textTheme
                      .headlineMedium!
                      .copyWith(color: Colors.white), // 調整文字顏色以配合背景
                ),
                const SizedBox(height: 24),
                TextFormField(
                  controller: _emailController,
                  decoration: InputDecoration(
                    labelText: '電子郵件',
                    border: const OutlineInputBorder(),
                    labelStyle:
                        TextStyle(color: Colors.white.withAlpha((255 * 0.7).round())),
                    enabledBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white70),
                    ),
                    focusedBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white),
                    ),
                    filled: true,
                    fillColor: Colors.white10, // 增加填充色
                  ),
                  style: const TextStyle(color: Colors.white), // 輸入文字顏色
                  keyboardType: TextInputType.emailAddress,
                  readOnly: true, // 電子郵件不允許修改
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _nameController,
                  decoration: InputDecoration(
                    labelText: '使用者名稱',
                    border: const OutlineInputBorder(),
                    labelStyle:
                        TextStyle(color: Colors.white.withAlpha((255 * 0.7).round())),
                    enabledBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white70),
                    ),
                    focusedBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white),
                    ),
                    filled: true,
                    fillColor: Colors.white10, // 增加填充色
                  ),
                  style: const TextStyle(color: Colors.white),
                  validator: (value) {
                    if (value == null || value.isEmpty) {
                      return '請輸入使用者名稱';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<String>(
                  decoration: InputDecoration(
                    labelText: '性別',
                    border: const OutlineInputBorder(),
                    labelStyle:
                        TextStyle(color: Colors.white.withAlpha((255 * 0.7).round())),
                    enabledBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white70),
                    ),
                    focusedBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white),
                    ),
                    filled: true,
                    fillColor: Colors.white10, // 增加填充色
                  ),
                  dropdownColor: Colors.grey[800], // 下拉選單背景色
                  value: _gender,
                  items: const <String>['男', '女', '其他']
                      .map<DropdownMenuItem<String>>((String value) {
                    return DropdownMenuItem<String>(
                      value: value,
                      child: Text(
                        value,
                        style: const TextStyle(color: Colors.white), // 選項文字顏色
                      ),
                    );
                  }).toList(),
                  onChanged: (String? newValue) {
                    setState(() {
                      _gender = newValue;
                    });
                  },
                  style: const TextStyle(color: Colors.white), // 選取後的文字顏色
                  validator: (value) {
                    if (value == null || value.isEmpty) {
                      return '請選擇性別';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 16),
                GestureDetector(
                  onTap: () => _selectBirthDate(context),
                  child: AbsorbPointer(
                    child: TextFormField(
                      decoration: InputDecoration(
                        labelText: _birthDate == null
                            ? '選擇出生日期'
                            : DateFormat('yyyy-MM-dd').format(_birthDate!),
                        border: const OutlineInputBorder(),
                        labelStyle:
                            TextStyle(color: Colors.white.withAlpha((255 * 0.7).round())),
                        enabledBorder: const OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white70),
                        ),
                        focusedBorder: const OutlineInputBorder(
                          borderSide: BorderSide(color: Colors.white),
                        ),
                        suffixIcon: const Icon(Icons.calendar_today,
                            color: Colors.white), // 圖示顏色
                        filled: true,
                        fillColor: Colors.white10, // 增加填充色
                      ),
                      style: const TextStyle(color: Colors.white),
                      controller: TextEditingController(
                          text: _birthDate == null
                              ? ''
                              : DateFormat('yyyy-MM-dd').format(_birthDate!)),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<String>(
                  decoration: InputDecoration(
                    labelText: '專屬九星',
                    border: const OutlineInputBorder(),
                    labelStyle:
                        TextStyle(color: Colors.white.withAlpha((255 * 0.7).round())),
                    enabledBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white70),
                    ),
                    focusedBorder: const OutlineInputBorder(
                      borderSide: BorderSide(color: Colors.white),
                    ),
                    filled: true,
                    fillColor: Colors.white10, // 增加填充色
                  ),
                  dropdownColor: Colors.grey[800], // 下拉選單背景色
                  value: _exclusiveNineStar,
                  items: nineStars
                      .map((String value) => DropdownMenuItem<String>(
                            value: value,
                            child: Text(
                              value,
                              style:
                                  const TextStyle(color: Colors.white), // 選項文字顏色
                            ),
                          ))
                      .toList(),
                  onChanged: (String? newValue) {
                    setState(() {
                      _exclusiveNineStar = newValue;
                    });
                  },
                  style: const TextStyle(color: Colors.white), // 選取後的文字顏色
                ),
                const SizedBox(height: 32),
                ElevatedButton(
                  onPressed: _submitForm,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Theme.of(context).colorScheme.primary,
                    foregroundColor: Theme.of(context).colorScheme.onPrimary,
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8.0),
                    ),
                  ),
                  child: const Text(
                    '儲存',
                    style: TextStyle(fontSize: 18),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
