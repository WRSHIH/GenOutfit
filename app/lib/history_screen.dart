import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'widgets/outfit_card.dart';
import 'main.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  HistoryScreenState createState() => HistoryScreenState(); // 修正: 移除底線
}

class HistoryScreenState extends State<HistoryScreen> {
  // 修正: 移除底線
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      Provider.of<OutfitNotifier>(context, listen: false).loadHistory();
    });
  }

  @override
  Widget build(BuildContext context) {
    final history = Provider.of<OutfitNotifier>(context).history;

    return Container(
      decoration: const BoxDecoration(
        image: DecorationImage(
          image: AssetImage('assets/Black Modern Phone Wallpaper.jpg'),
          fit: BoxFit.cover,
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '歷史穿搭紀錄',
              style: Theme.of(context)
                  .textTheme
                  .headlineMedium!
                  .copyWith(color: Colors.white),
            ),
            const SizedBox(height: 16),
            Expanded(
              child: history.isEmpty
                  ? const Center(
                      child: Text('還沒有歷史穿搭紀錄',
                          style: TextStyle(color: Colors.white)))
                  : ListView.builder(
                      itemCount: history.length,
                      itemBuilder: (context, index) {
                        final outfit = history[index];
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 16.0),
                          child: OutfitCard(outfit: outfit),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }
}
