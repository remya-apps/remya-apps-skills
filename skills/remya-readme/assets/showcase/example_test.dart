// A minimal showcase scene. Copy beside `support.dart` as a starting point and
// replace the widget with the app's real one fed with sample data.
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support.dart';

void main() {
  testWidgets('example card', (tester) async {
    await loadShowcaseFonts(tester);
    await captureAdaptive(
      tester,
      'card-example',
      const Size(420, 240),
      (brightness) => showcaseApp(
        brightness: brightness,
        child: const Align(
          alignment: .topCenter,
          child: Card(
            margin: .all(24),
            child: Padding(padding: .all(24), child: Text('Example')),
          ),
        ),
      ),
      // Fail loudly when sample data or fonts break the scene.
      verify: (tester, _) async =>
          expect(find.text('Example'), findsOneWidget),
    );
    // Unmount, so no timers or tickers outlive the test.
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
