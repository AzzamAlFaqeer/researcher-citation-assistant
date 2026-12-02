import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

/// Transport abstraction so widget tests can inject a fake.
abstract class Api {
  Future<String> health();
  Future<List<DocumentInfo>> listDocuments();
  Future<DocumentInfo> uploadPdf(String filename, List<int> bytes);
  Future<AskResult> ask(String question);
  Future<void> deleteDocument(String file);
}

class ApiClient implements Api {
  final String baseUrl;
  final http.Client _client;

  ApiClient({String? baseUrl, http.Client? client})
      : baseUrl = baseUrl ??
            const String.fromEnvironment('API_BASE_URL',
                defaultValue: 'http://localhost:8000'),
        _client = client ?? http.Client();

  Never _fail(http.Response res) {
    try {
      final body = jsonDecode(utf8.decode(res.bodyBytes));
      final detail = body['detail'];
      if (detail is Map<String, dynamic>) {
        throw ApiError.fromJson(detail);
      }
    } on ApiError {
      rethrow;
    } catch (_) {
      // fall through to generic error
    }
    throw ApiError(
      ar: 'نعتذر منك. حدث خطأ غير متوقع (رمز ${res.statusCode}).',
      en: 'We are sorry. Unexpected error (status ${res.statusCode}).',
      suggestionsAr: const ['حاول مرة أخرى، وأعد تشغيل الخادم إن استمر الخطأ.'],
    );
  }

  Future<T> _guard<T>(Future<T> Function() run) async {
    try {
      return await run();
    } on ApiError {
      rethrow;
    } catch (_) {
      throw ApiError.unreachable();
    }
  }

  @override
  Future<String> health() => _guard(() async {
        final res = await _client.get(Uri.parse('$baseUrl/health'));
        if (res.statusCode != 200) _fail(res);
        final body = jsonDecode(utf8.decode(res.bodyBytes));
        return body['engine'] as String;
      });

  @override
  Future<List<DocumentInfo>> listDocuments() => _guard(() async {
        final res = await _client.get(Uri.parse('$baseUrl/documents'));
        if (res.statusCode != 200) _fail(res);
        final body = jsonDecode(utf8.decode(res.bodyBytes));
        return (body['documents'] as List)
            .map((d) => DocumentInfo.fromJson(d as Map<String, dynamic>))
            .toList();
      });

  @override
  Future<DocumentInfo> uploadPdf(String filename, List<int> bytes) =>
      _guard(() async {
        final request = http.MultipartRequest(
            'POST', Uri.parse('$baseUrl/documents'))
          ..files.add(
              http.MultipartFile.fromBytes('file', bytes, filename: filename));
        final streamed = await _client.send(request);
        final res = await http.Response.fromStream(streamed);
        if (res.statusCode != 200) _fail(res);
        final body = jsonDecode(utf8.decode(res.bodyBytes));
        return DocumentInfo.fromJson(body['report'] as Map<String, dynamic>);
      });

  @override
  Future<AskResult> ask(String question) => _guard(() async {
        final res = await _client.post(
          Uri.parse('$baseUrl/ask'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'question': question}),
        );
        if (res.statusCode != 200) _fail(res);
        return AskResult.fromJson(
            jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>);
      });

  @override
  Future<void> deleteDocument(String file) => _guard(() async {
        final res = await _client
            .delete(Uri.parse('$baseUrl/documents/${Uri.encodeComponent(file)}'));
        if (res.statusCode != 200) _fail(res);
      });
}
