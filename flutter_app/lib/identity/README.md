# Ink and Manuscript identity

Reusable visual identity: tokens, theme, custom line icons, brand mark,
panels, pills, motion and page transitions. Nothing in this folder imports
the app, so it can be copied into another Flutter project (or moved to a
package) as is.

Use it:

    import 'identity/identity.dart';
    MaterialApp(
      theme: buildIdentityTheme(Brightness.light),
      darkTheme: buildIdentityTheme(Brightness.dark),
      ...
    );
    final t = IdTokens.of(context);   // colors for custom widgets

Files: tokens.dart (colors, radii, durations), theme.dart (ThemeData),
icons.dart (16 painted icons, `IdIconView`), widgets.dart (BrandMark, Panel,
Pill, IconAction, SectionTitle, IdProgressBar, PagesIllustration),
motion.dart (Reveal, Pulse, IdPageTransitions, reducedMotion).

To reskin for another product: change the colors in `IdTokens.light` and
`IdTokens.dark` (primary, gold, machine), redraw `_MarkPainter` for the
logo, and add icons to the `IdIcon` enum. Motion follows the system
reduced-motion setting automatically.
