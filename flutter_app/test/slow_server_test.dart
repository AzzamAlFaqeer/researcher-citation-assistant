import 'dart:async';

import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/identity/identity.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

class _SlowApi extends Fake implements Api {
  @override
  Future<String> health() async => 'ok';
  @override
  Future<List<DocumentInfo>> listDocuments() async {
    await Future<void>.delayed(const Duration(seconds: 6));
    return [DocumentInfo(file: 'a.pdf', pages: 1, chunks: 1, ocrPages: 0)];
  }
}

final trashButton = find.byWidgetPredicate(
  (w) => w is IconAction && w.icon == IdIcon.trash,
  skipOffstage: false,
);

void main() {
  publicDemoTests();
  testWidgets('a slow server shows the polite waking-up note', (t) async {
    t.view.physicalSize = const Size(1200, 2400);
    t.view.devicePixelRatio = 2;
    addTearDown(t.view.reset);
    await t.pumpWidget(CitationAssistantApp(api: _SlowApi()));
    await t.pump(const Duration(seconds: 5));
    await t.pump();
    expect(find.byKey(const Key('waking-note')), findsWidgets);
    await t.pump(const Duration(seconds: 3));
    await t.pumpAndSettle();
    expect(find.byKey(const Key('waking-note')), findsNothing);
  });

  test('a request is retried once, then fails with the polite error', () async {
    var calls = 0;
    final api = ApiClient(
      baseUrl: 'http://x',
      retryDelay: Duration.zero,
      client: MockClient((_) async {
        calls++;
        throw http.ClientException('down');
      }),
    );
    await expectLater(api.health(), throwsA(isA<ApiError>()));
    expect(calls, 2);
  });

  test('a request that wakes up on the retry succeeds', () async {
    var calls = 0;
    final api = ApiClient(
      baseUrl: 'http://x',
      retryDelay: Duration.zero,
      client: MockClient((_) async {
        if (++calls == 1) throw http.ClientException('cold');
        return http.Response('{"engine":"keyword-v3"}', 200);
      }),
    );
    expect(await api.health(), 'keyword-v3');
  });

  test('a hung request times out into the polite error', () async {
    final api = ApiClient(
      baseUrl: 'http://x',
      requestTimeout: const Duration(milliseconds: 50),
      retryDelay: Duration.zero,
      client: MockClient((_) => Completer<http.Response>().future),
    );
    await expectLater(api.health(), throwsA(isA<ApiError>()));
  });
}

class _OneDocApi extends Fake implements Api {
  @override
  Future<String> health() async => 'ok';
  @override
  Future<List<DocumentInfo>> listDocuments() async => [
    DocumentInfo(file: 'sample.pdf', pages: 1, chunks: 1, ocrPages: 0),
  ];
}

void publicDemoTests() {
  testWidgets('public demo hides upload and delete and says sample-only', (
    t,
  ) async {
    t.view.physicalSize = const Size(1200, 2400);
    t.view.devicePixelRatio = 2;
    addTearDown(() {
      t.view.reset();
      publicDemo = false;
    });
    publicDemo = true;
    await t.pumpWidget(CitationAssistantApp(api: _OneDocApi()));
    await t.pumpAndSettle();
    expect(find.byKey(const Key('sample-only-note')), findsOneWidget);
    expect(find.text('رفع PDF'), findsNothing);
    expect(find.text('Upload PDF'), findsNothing);
    expect(
      find.textContaining('sample.pdf', skipOffstage: false),
      findsWidgets,
    );
    expect(trashButton, findsNothing);
  });

  testWidgets('private build keeps upload and delete', (t) async {
    t.view.physicalSize = const Size(1200, 2400);
    t.view.devicePixelRatio = 2;
    addTearDown(t.view.reset);
    await t.pumpWidget(CitationAssistantApp(api: _OneDocApi()));
    await t.pumpAndSettle();
    expect(find.byKey(const Key('sample-only-note')), findsNothing);
    expect(trashButton, findsOneWidget);
  });
}
