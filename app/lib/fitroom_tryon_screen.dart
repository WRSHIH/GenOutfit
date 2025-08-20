import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart'; // 新增導入

class FitRoomTryOnScreen extends StatefulWidget {
  const FitRoomTryOnScreen({super.key});

  @override
  State<FitRoomTryOnScreen> createState() => _FitRoomTryOnScreenState();
}

class _FitRoomTryOnScreenState extends State<FitRoomTryOnScreen> {
  File? _modelImage; // 個人照
  File? _upperClothImage; // 上衣
  File? _lowerClothImage; // 褲子
  bool _isLoading = false;
  String _taskId = '';
  String _status = '';
  String _resultUrl = '';
  String _errorMessage = '';
  Timer? _pollingTimer;

  final String _apiBaseUrl = 'https://platform.fitroom.app';
  final String _apiKey =
      'd68741580c0a44919ef73ee5f2c6c828ed1a7f27eead1611bac705d8c01b370c'; // 您的 API Key

  // 選擇圖像
  Future<void> _pickImage(String type) async {
    final picker = ImagePicker();
    final pickedFile = await picker.pickImage(source: ImageSource.gallery);
    if (pickedFile != null) {
      setState(() {
        if (type == 'model') {
          _modelImage = File(pickedFile.path);
        } else if (type == 'upper') {
          _upperClothImage = File(pickedFile.path);
        } else if (type == 'lower') {
          _lowerClothImage = File(pickedFile.path);
        }
      });
    }
  }

  // 下載並儲存圖片
  Future<void> _downloadAndSaveImage(String url) async {
    try {
      final response = await http.get(Uri.parse(url));
      if (response.statusCode == 200) {
        final directory = await getExternalStorageDirectory(); // 獲取外部儲存路徑
        if (directory != null) {
          final fileName =
              'tryon_result_${DateTime.now().millisecondsSinceEpoch}.jpg';
          final filePath = '${directory.path}/$fileName';
          final file = File(filePath);
          await file.writeAsBytes(response.bodyBytes);
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text('圖片已儲存至: $filePath')),
          );
        } else {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('無法獲取儲存路徑！')),
          );
        }
      } else {
        throw Exception('下載失敗，狀態碼: ${response.statusCode}');
      }
    } catch (e) {
      setState(() {
        _errorMessage = '下載圖片錯誤: $e';
      });
    }
  }

  // 創建 Try-On 任務 (Combo mode)
  Future<void> _createTryOnTask() async {
    if (_modelImage == null ||
        _upperClothImage == null ||
        _lowerClothImage == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('請選擇所有圖像！')),
      );
      return;
    }

    setState(() {
      _isLoading = true;
      _taskId = '';
      _status = '';
      _resultUrl = '';
      _errorMessage = '';
    });

    final url = Uri.parse('$_apiBaseUrl/api/tryon/v2/tasks');
    final request = http.MultipartRequest('POST', url);
    request.headers['X-API-KEY'] = _apiKey;

    request.fields['cloth_type'] = 'combo';
    request.fields['hd_mode'] = 'true'; // 可選，高品質模式

    request.files.add(
        await http.MultipartFile.fromPath('model_image', _modelImage!.path));
    request.files.add(await http.MultipartFile.fromPath(
        'cloth_image', _upperClothImage!.path)); // 上衣
    request.files.add(await http.MultipartFile.fromPath(
        'lower_cloth_image', _lowerClothImage!.path)); // 褲子

    try {
      final response = await request.send();
      final responseBody = await response.stream.bytesToString();
      final jsonResponse = json.decode(responseBody);

      if (response.statusCode == 200 && jsonResponse['task_id'] != null) {
        setState(() {
          _taskId = jsonResponse['task_id'];
          _status = jsonResponse['status'];
        });
        _startPolling();
      } else {
        throw Exception('任務創建失敗: ${jsonResponse['error'] ?? '未知錯誤'}');
      }
    } catch (e) {
      setState(() {
        _errorMessage = '錯誤: $e';
        _isLoading = false;
      });
    }
  }

  // 輪詢任務狀態
  void _startPolling() {
    _pollingTimer = Timer.periodic(const Duration(seconds: 2), (timer) async {
      if (_taskId.isEmpty) {
        timer.cancel();
        return;
      }

      final url = Uri.parse('$_apiBaseUrl/api/tryon/v2/tasks/$_taskId');
      final response = await http.get(url, headers: {'X-API-KEY': _apiKey});

      if (response.statusCode == 200) {
        final jsonResponse = json.decode(response.body);
        setState(() {
          _status = jsonResponse['status'];
        });

        if (_status == 'COMPLETED') {
          setState(() {
            _resultUrl = jsonResponse['download_signed_url'] ?? '';
            _isLoading = false;
          });
          //await _downloadAndSaveImage(_resultUrl); // 自動下載並儲存圖片
          timer.cancel();
        } else if (_status == 'FAILED') {
          setState(() {
            _errorMessage = jsonResponse['error'] ?? '任務失敗';
            _isLoading = false;
          });
          timer.cancel();
        }
      } else {
        setState(() {
          _errorMessage = '輪詢失敗: ${response.reasonPhrase}';
          _isLoading = false;
        });
        timer.cancel();
      }
    });
  }

  @override
  void dispose() {
    _pollingTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('-- 虛擬試穿 --')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ElevatedButton(
              onPressed: () => _pickImage('model'),
              child: Text(_modelImage == null
                  ? '選擇個人照 (Model)'
                  : '已選擇: ${_modelImage!.path.split('/').last}'),
            ),
            const SizedBox(height: 8),
            ElevatedButton(
              onPressed: () => _pickImage('upper'),
              child: Text(_upperClothImage == null
                  ? '選擇上衣'
                  : '已選擇: ${_upperClothImage!.path.split('/').last}'),
            ),
            const SizedBox(height: 8),
            ElevatedButton(
              onPressed: () => _pickImage('lower'),
              child: Text(_lowerClothImage == null
                  ? '選擇褲子'
                  : '已選擇: ${_lowerClothImage!.path.split('/').last}'),
            ),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: _isLoading ? null : _createTryOnTask,
              child: const Text('開始試穿 (Combo Mode)'),
            ),
            if (_isLoading) const Center(child: CircularProgressIndicator()),
            if (_taskId.isNotEmpty) Text('任務 ID: $_taskId'),
            if (_status.isNotEmpty) Text('目前狀態: $_status'),
            if (_resultUrl.isNotEmpty)
              Column(
                children: [
                  const Text('結果圖像 URL:'),
                  Text(_resultUrl, style: const TextStyle(color: Colors.blue)),
                  Image.network(_resultUrl,
                      errorBuilder: (context, error, stackTrace) =>
                          const Text('無法載入圖像')),
                ],
              ),
            if (_errorMessage.isNotEmpty)
              Text('錯誤: $_errorMessage',
                  style: const TextStyle(color: Colors.red)),
          ],
        ),
      ),
    );
  }
}
