// 在 widgets/outfit_card.dart
import 'package:flutter/material.dart';

class OutfitCard extends StatelessWidget {
  final Map<String, dynamic> outfit;
  final bool isSelected;
  final VoidCallback? onTap; // 讓它成為可選的

  // 移除了 showDetails 屬性，因為不再直接顯示天氣和場合
  // final bool showDetails;

  const OutfitCard({
    super.key,
    required this.outfit,
    this.isSelected = false,
    this.onTap,
    // 移除了 showDetails 屬性
    // this.showDetails = false, // 預設為 false
  });

  @override
  Widget build(BuildContext context) {
    // 獲取穿搭資訊
    final String recommendationReason =
        outfit['recommendation_reason'] ?? '無穿搭名稱';
    final String imageUrl = outfit['image_url'] ?? '';
    // 移除了 weatherSuggestion 和 occasion 的提取，因為 JSON 中沒有直接的欄位
    // final String weatherSuggestion = outfit['weather_suggestion'] ?? '無天氣建議';
    // final String occasion = outfit['occasion'] ?? '無場合建議';

    return GestureDetector(
      onTap: onTap,
      child: Card(
        color: isSelected ? Colors.blue.shade100 : Colors.white, // 選中時的顏色
        elevation: 4,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: isSelected
              ? const BorderSide(color: Colors.blueAccent, width: 2)
              : BorderSide.none,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // 穿搭圖片
            ClipRRect(
              borderRadius:
                  const BorderRadius.vertical(top: Radius.circular(12)),
              child: imageUrl.isNotEmpty
                  ? Image.network(
                      imageUrl,
                      height: 200,
                      width: double.infinity,
                      fit: BoxFit.cover,
                      // 新增 loadingBuilder 以在圖片載入時顯示進度指示器
                      loadingBuilder: (context, child, loadingProgress) {
                        if (loadingProgress == null) return child;
                        return Container(
                          height: 200,
                          width: double.infinity,
                          color: Colors.grey[200],
                          child: Center(
                            child: CircularProgressIndicator(
                              value: loadingProgress.expectedTotalBytes != null
                                  ? loadingProgress.cumulativeBytesLoaded /
                                      loadingProgress.expectedTotalBytes!
                                  : null,
                              color: Colors.grey,
                            ),
                          ),
                        );
                      },
                      errorBuilder: (context, error, stackTrace) => Container(
                        height: 200,
                        width: double.infinity,
                        color: Colors.grey[200],
                        child:
                            const Icon(Icons.broken_image, color: Colors.grey),
                      ),
                    )
                  : Container(
                      height: 200,
                      width: double.infinity,
                      color: Colors.grey[200],
                      child: const Icon(Icons.image, color: Colors.grey),
                    ),
            ),
            Padding(
              padding: const EdgeInsets.all(12.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '穿搭名稱: $recommendationReason',
                    style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Colors.black),
                  ),
                  // 移除了天氣建議和場合的顯示，因為它們不在 JSON 回應中
                  /*
                  if (showDetails) ...[
                    const SizedBox(height: 4),
                    Text(
                      '天氣建議: $weatherSuggestion',
                      style: TextStyle(fontSize: 14, color: Colors.grey[700]),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      '場合: $occasion',
                      style: TextStyle(fontSize: 14, color: Colors.grey[700]),
                    ),
                  ],
                  */
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
