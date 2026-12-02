import 'dart:io';

import 'package:integration_test/integration_test_driver_extended.dart';

/// Host-side driver: saves every screenshot the test takes into the
/// directory named by the SHOT_DIR environment variable (default shots/).
Future<void> main() async {
  final dir = Directory(Platform.environment['SHOT_DIR'] ?? 'shots')
    ..createSync(recursive: true);
  await integrationDriver(
    onScreenshot: (name, bytes, [args]) async {
      File('${dir.path}/$name.png').writeAsBytesSync(bytes);
      return true;
    },
  );
}
