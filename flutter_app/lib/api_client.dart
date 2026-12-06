import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

/// Transport abstraction so widget tests can inject a fake.
abstract class Api {
  Future<String> health();
  Future<List<DocumentInfo>> listDocuments();
  Future<String> startUpload(String filename, List<int> bytes);
  Future<UploadJob> uploadStatus(String jobId);
  Future<AskResult> ask(String question, {bool wholeBook = false});
  Future<SummaryResult> summarize({String? file});
  Future<void> deleteDocument(String file);
}

class ApiClient implements Api {
  final String baseUrl;
  final http.Client _client;

  /// A free hosted server sleeps when idle and can take a minute to wake, so
  /// requests wait long and are retried once before giving up politely.
  final Duration requestTimeout;
  final Duration retryDelay;

  ApiClient({
    String? baseUrl,
    http.Client? client,
    this.requestTimeout = const Duration(seconds: 100),
    this.retryDelay = const Duration(seconds: 2),
  }) : baseUrl =
           baseUrl ??
           const String.fromEnvironment(
             'API_BASE_URL',
             defaultValue: 'http://localhost:8000',
           ),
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
      suggestionsEn: const [
        'Try again, and restart the server if it keeps failing.',
      ],
    );
  }

  Future<T> _guard<T>(
    Future<T> Function() run, {
    bool retry = true,
    Duration? timeout,
  }) async {
    final limit = timeout ?? requestTimeout;
    for (var attempt = 0; ; attempt++) {
      try {
        return await run().timeout(limit);
      } on ApiError {
        rethrow;
      } catch (_) {
        if (!retry || attempt >= 1) throw ApiError.unreachable();
        await Future<void>.delayed(retryDelay);
      }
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
  Future<String> startUpload(String filename, List<int> bytes) => _guard(
    () async {
      final request =
          http.MultipartRequest('POST', Uri.parse('$baseUrl/documents/jobs'))
            ..files.add(
              http.MultipartFile.fromBytes('file', bytes, filename: filename),
            );
      final streamed = await _client.send(request);
      final res = await http.Response.fromStream(streamed);
      if (res.statusCode != 202) _fail(res);
      final body = jsonDecode(utf8.decode(res.bodyBytes));
      return body['job_id'] as String;
    },
    retry: false,
    timeout: const Duration(minutes: 5),
  );

  @override
  Future<UploadJob> uploadStatus(String jobId) => _guard(() async {
    final res = await _client.get(Uri.parse('$baseUrl/documents/jobs/$jobId'));
    if (res.statusCode != 200) _fail(res);
    return UploadJob.fromJson(
      jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>,
    );
  });

  @override
  Future<AskResult> ask(String question, {bool wholeBook = false}) =>
      _guard(() async {
        final res = await _client.post(
          Uri.parse('$baseUrl/ask'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'question': question, 'whole_book': wholeBook}),
        );
        if (res.statusCode != 200) _fail(res);
        final body =
            jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        // A question the documents cannot answer is a normal 200 refusal; the
        // app shows it as the same polite apology card as any server error.
        if (body['refused'] == true && body['error'] is Map<String, dynamic>) {
          throw ApiError.fromJson(body['error'] as Map<String, dynamic>);
        }
        return AskResult.fromJson(body);
      });

  @override
  Future<SummaryResult> summarize({String? file}) => _guard(() async {
    final res = await _client.post(
      Uri.parse('$baseUrl/summarize'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'file': file}),
    );
    if (res.statusCode != 200) _fail(res);
    return SummaryResult.fromJson(
      jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>,
    );
  });

  @override
  Future<void> deleteDocument(String file) => _guard(() async {
    final res = await _client.delete(
      Uri.parse('$baseUrl/documents/${Uri.encodeComponent(file)}'),
    );
    if (res.statusCode != 200) _fail(res);
  });
}

/// Uploads a PDF and waits for the server to finish processing it, reporting
/// page progress. Throws the server's polite [ApiError] if processing fails.
Future<DocumentInfo> uploadAndWait(
  Api api,
  String filename,
  List<int> bytes, {
  void Function(int page, int total)? onProgress,
  Duration pollInterval = const Duration(seconds: 1),
}) async {
  final jobId = await api.startUpload(filename, bytes);
  while (true) {
    final job = await api.uploadStatus(jobId);
    if (job.status == 'done' && job.report != null) return job.report!;
    if (job.status == 'error') {
      throw job.error ?? ApiError.unreachable();
    }
    onProgress?.call(job.page, job.total);
    await Future<void>.delayed(pollInterval);
  }
}
