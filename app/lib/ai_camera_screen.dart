import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'dart:io';
import 'dart:developer' as developer;
import 'package:http/http.dart' as http;
import 'dart:convert';
import 'dart:async';
import 'package:provider/provider.dart';
import 'package:path/path.dart' as path;
import 'package:http_parser/http_parser.dart';
import 'main.dart'; // 確保匯入 main.dart
import 'package:image/image.dart' as img; // 確保有這個導入和別名

class AICameraScreen extends StatefulWidget {
  const AICameraScreen({super.key});

  @override
  State<AICameraScreen> createState() => _AICameraScreenState();
}

class _AICameraScreenState extends State<AICameraScreen> {
  File? _imageFile;
  final ImagePicker _picker = ImagePicker();
  bool _isSaving = false;

  // 移除了硬編碼的 _baseUrl，將從 AuthNotifier 動態獲取

  Future<void> _pickImage(ImageSource source) async {
    final pickedFile = await _picker.pickImage(source: source);
    if (!mounted) return;
    if (pickedFile != null) {
      try {
        final originalImageFile = File(pickedFile.path);
        final bytes = await originalImageFile.readAsBytes();
        // 確保使用 image 套件的 decodeImage
        img.Image? originalImage = img.decodeImage(bytes);

        if (originalImage != null) {
          // 將圖片調整大小為 350x512
          img.Image resizedImage =
              img.copyResize(originalImage, width: 350, height: 512);

          final tempDir = Directory.systemTemp;
          final resizedImageFile = File(
              '${tempDir.path}/${DateTime.now().microsecondsSinceEpoch}.jpg');
          await resizedImageFile.writeAsBytes(img.encodeJpg(resizedImage));

          setState(() {
            _imageFile = resizedImageFile;
          });

          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('圖片已選取並調整大小'),
            ),
          );
        } else {
          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('圖片格式不支援！'),
            ),
          );
        }
      } catch (e) {
        developer.log('調整圖片大小失敗: $e', name: 'AICameraScreen');
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('圖片處理失敗: $e'),
          ),
        );
      }
    }
  }

  void _clearImage() {
    setState(() {
      _imageFile = null;
    });
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('圖片已清除'),
      ),
    );
  }

  // 存入衣櫃
  Future<void> _addToWardrobe() async {
    if (_imageFile == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('請先選擇一張圖片！')),
      );
      return;
    }
    setState(() {
      _isSaving = true;
    });
    try {
      if (!mounted) return;
      final authNotifier = Provider.of<AuthNotifier>(context, listen: false);
      final accessToken = authNotifier.user?['access_token'];
      final baseUrl = authNotifier.baseUrl; // 從 AuthNotifier 獲取 baseUrl
      
      if (accessToken == null || baseUrl == null) {
        throw Exception('未找到 Access Token 或 Base URL，請先登入。');
      }
      // 將圖片上傳到衣櫃
      final responseData =
          await _uploadImageToWardrobe(_imageFile!, accessToken, baseUrl);
      developer.log('存入衣櫃成功，後端響應數據: $responseData', name: 'AICameraScreen');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('圖片已成功存入衣櫃！')),
      );
      _clearImage();
    } catch (e) {
      developer.log('存入衣櫃失敗: $e', name: 'AICameraScreen');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('存入衣櫃失敗: $e')),
      );
    } finally {
      // 確保 _isSaving 總是重置為 false
      _isSaving = false;
      if (mounted) { // 只有在 mounted 時才調用 setState
        setState(() {});
      }
    }
  }

  // 存入個人照
  Future<void> _addToPersonalPhotos() async {
    if (_imageFile == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('請先選擇一張圖片！')),
      );
      return;
    }
    setState(() {
      _isSaving = true;
    });
    try {
      if (!mounted) return;
      final authNotifier = Provider.of<AuthNotifier>(context, listen: false);
      final accessToken = authNotifier.user?['access_token'];
      final baseUrl = authNotifier.baseUrl; // 從 AuthNotifier 獲取 baseUrl

      if (accessToken == null || baseUrl == null) {
        throw Exception('未找到 Access Token 或 Base URL，請先登入。');
      }
      // 將圖片上傳到個人照
      final responseData =
          await _uploadImageToPersonal(_imageFile!, accessToken, baseUrl);
      developer.log('存入個人照成功，後端響應數據: $responseData', name: 'AICameraScreen');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('圖片已成功存入個人照！')),
      );
      _clearImage();
    } catch (e) {
      developer.log('存入個人照失敗: $e', name: 'AICameraScreen');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('存入個人照失敗: $e')),
      );
    } finally {
      // 確保 _isSaving 總是重置為 false
      _isSaving = false;
      if (mounted) { // 只有在 mounted 時才調用 setState
        setState(() {});
      }
    }
  }

  // 上傳衣櫃圖片函式
  Future<Map<String, dynamic>> _uploadImageToWardrobe(
      File imageFile, String accessToken, String baseUrl) async {
    final uri = Uri.parse('$baseUrl/api/images/clothes'); // 使用動態 baseUrl
    developer.log('上傳衣櫃圖片到: $uri', name: 'AICameraScreen');
    var request = http.MultipartRequest('POST', uri);
    request.headers['Authorization'] = 'Bearer $accessToken';
    String extension = path.extension(imageFile.path).toLowerCase();
    MediaType contentType;
    if (extension == '.jpg' || extension == '.jpeg') {
      contentType = MediaType('image', 'jpeg');
    } else if (extension == '.png') {
      contentType = MediaType('image', 'png');
    } else {
      contentType = MediaType('image', 'jpeg'); // 預設為 jpeg
    }
    request.files.add(
      await http.MultipartFile.fromPath(
        'files', // 後端期望的 field name 是 'files'
        imageFile.path,
        contentType: contentType,
      ),
    );
    final response = await request.send().timeout(const Duration(seconds: 30));
    final responseBody = await response.stream.bytesToString();

    // 修正: 處理 201 Created 狀態碼
    if (response.statusCode == 200 || response.statusCode == 201) {
      return json.decode(responseBody);
    } else {
      throw Exception('上傳失敗，狀態碼: ${response.statusCode}, 訊息: $responseBody');
    }
  }

  // 上傳個人照圖片函式
  Future<Map<String, dynamic>> _uploadImageToPersonal(
      File imageFile, String accessToken, String baseUrl) async {
    final uri = Uri.parse('$baseUrl/api/images/person'); // 使用動態 baseUrl
    developer.log('上傳個人照圖片到: $uri', name: 'AICameraScreen');
    var request = http.MultipartRequest('POST', uri);
    request.headers['Authorization'] = 'Bearer $accessToken';
    String extension = path.extension(imageFile.path).toLowerCase();
    MediaType contentType;
    if (extension == '.jpg' || extension == '.jpeg') {
      contentType = MediaType('image', 'jpeg');
    } else if (extension == '.png') {
      contentType = MediaType('image', 'png');
    } else {
      contentType = MediaType('image', 'jpeg'); // 預設為 jpeg
    }
    request.files.add(
      await http.MultipartFile.fromPath(
        'file', // 後端期望的 field name 是 'file'
        imageFile.path,
        contentType: contentType,
      ),
    );
    final response = await request.send().timeout(const Duration(seconds: 30));
    final responseBody = await response.stream.bytesToString();
    // 修正: 處理 201 Created 狀態碼
    if (response.statusCode == 200 || response.statusCode == 201) {
      return json.decode(responseBody);
    } else {
      throw Exception('上傳失敗，狀態碼: ${response.statusCode}, 訊息: $responseBody');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        image: DecorationImage(
          image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
          fit: BoxFit.cover,
        ),
      ),
      child: Scaffold(
        backgroundColor: Colors.transparent,
        appBar: AppBar(
          backgroundColor: Colors.transparent,
          elevation: 0,
        ),
        body: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            children: <Widget>[
              Expanded(
                child: Center(
                  child: _imageFile == null
                      ? const Text('請從相機拍照或從圖庫選擇照片',
                          style: TextStyle(color: Colors.white))
                      : Image.file(
                          _imageFile!,
                          height: MediaQuery.of(context).size.height * 0.5,
                          fit: BoxFit.contain,
                        ),
                ),
              ),
              const SizedBox(height: 20),
              if (_imageFile == null)
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: <Widget>[
                    Expanded(
                      child: ElevatedButton.icon(
                        onPressed: _isSaving
                            ? null
                            : () => _pickImage(ImageSource.camera),
                        icon: const Icon(Icons.camera_alt),
                        label: const Text('相機'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: ElevatedButton.icon(
                        onPressed: _isSaving
                            ? null
                            : () => _pickImage(ImageSource.gallery),
                        icon: const Icon(Icons.photo_library),
                        label: const Text('圖庫'),
                      ),
                    ),
                  ],
                )
              else
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: [
                    Expanded(
                      flex: 3,
                      child: ElevatedButton.icon(
                        onPressed: _isSaving ? null : _addToPersonalPhotos,
                        icon: _isSaving
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Colors.white,
                                ),
                              )
                            : const Icon(Icons.person_add),
                        label: Text(_isSaving ? '儲存中...' : '存個人照'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      flex: 3,
                      child: ElevatedButton.icon(
                        onPressed: _isSaving ? null : _addToWardrobe,
                        icon: _isSaving
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Colors.white,
                                ),
                              )
                            : const Icon(Icons.checkroom),
                        label: Text(_isSaving ? '儲存中...' : '存入衣櫃'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      flex: 2,
                      child: ElevatedButton(
                        onPressed: _isSaving ? null : _clearImage,
                        child: const Text('清除'),
                      ),
                    ),
                  ],
                ),
            ],
          ),
        ),
      ),
    );
  }
}
