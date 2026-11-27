// Renders store-style screenshots of key screens with real fonts.
// Run: flutter test --tags screenshots --update-goldens test/screenshots_test.dart
// Output: test/screenshots/*.png (English only: the test fonts don't cover Devanagari/Telugu/Arabic).
@Tags(['screenshots'])
library;

import 'dart:io';

import 'package:assistant/screens/home_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'app_test.dart' show pumpApp;

Future<void> _loadFonts() async {
  final dir =
      '${Platform.environment['FLUTTER_ROOT'] ?? '/opt/flutter-sdk/flutter'}/bin/cache/artifacts/material_fonts';
  final roboto = FontLoader('Roboto');
  for (final w in ['Regular', 'Medium', 'Bold', 'Black']) {
    roboto.addFont(Future.value(ByteData.sublistView(File('$dir/Roboto-$w.ttf').readAsBytesSync())));
  }
  await roboto.load();
  final icons = FontLoader('MaterialIcons')
    ..addFont(Future.value(ByteData.sublistView(File('$dir/MaterialIcons-Regular.otf').readAsBytesSync())));
  await icons.load();
}

void main() {
  setUpAll(_loadFonts);

  Future<void> shot(WidgetTester tester, String name) async {
    await tester.pumpAndSettle();
    await expectLater(find.byType(MaterialApp), matchesGoldenFile('screenshots/$name.png'));
  }

  testWidgets('home', (tester) async {
    await pumpApp(tester);
    await shot(tester, '1_home');
  });

  testWidgets('approvals in chat', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.widgetWithText(SuggestionChip, 'Prepare my day for tomorrow'));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(Scrollable).first, const Offset(0, -260));
    await shot(tester, '2_approvals');
  });

  testWidgets('result in chat', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.widgetWithText(SuggestionChip, 'Prepare my day for tomorrow'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('approve-all')));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(Scrollable).first, const Offset(0, -2000));
    await shot(tester, '3_result');
  });

  testWidgets('agents', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Agents'));
    await shot(tester, '4_agents');
  });

  testWidgets('profile', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Profile'));
    await shot(tester, '5_profile');
  });

  testWidgets('upgrade', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('open-paywall')));
    await shot(tester, '6_upgrade');
  });
}
