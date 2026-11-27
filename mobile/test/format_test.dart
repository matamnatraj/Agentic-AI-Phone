import 'package:assistant/widgets/approval_card.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('times show in the offset the backend sent (account time zone), not the device zone', (tester) async {
    late BuildContext ctx;
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (c) {
            ctx = c;
            return const SizedBox();
          },
        ),
      ),
    );
    expect(formatWallTime(ctx, '2026-11-30T09:00:00+05:30'), 'Mon, Nov 30 9:00 AM');
    expect(formatWallTime(ctx, '2026-11-30T23:15:00-05:00'), 'Mon, Nov 30 11:15 PM');
    expect(formatWallTime(ctx, '2026-11-30T03:30:00Z'), 'Mon, Nov 30 3:30 AM');
  });
}
