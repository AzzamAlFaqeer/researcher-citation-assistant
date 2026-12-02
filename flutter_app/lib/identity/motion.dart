import 'package:material_ui/material_ui.dart';

import 'tokens.dart';

/// True when the user asked the system for reduced motion. On the web the
/// browser setting prefers-reduced-motion maps to this flag.
bool reducedMotion(BuildContext context) =>
    MediaQuery.maybeOf(context)?.disableAnimations ?? false;

/// Fades and lifts its child into place. With reduced motion the child
/// appears at once. [index] staggers siblings; the delay lives inside one
/// controller so no timers are left pending.
class Reveal extends StatefulWidget {
  final Widget child;
  final int index;
  final double lift;
  const Reveal({
    super.key,
    required this.child,
    this.index = 0,
    this.lift = 14,
  });

  @override
  State<Reveal> createState() => _RevealState();
}

class _RevealState extends State<Reveal> with SingleTickerProviderStateMixin {
  late final AnimationController _c;
  static const _step = 70; // ms between siblings
  static const _dur = 420;

  @override
  void initState() {
    super.initState();
    final delay = (widget.index.clamp(0, 8)) * _step;
    _c = AnimationController(
      vsync: this,
      duration: Duration(milliseconds: delay + _dur),
    );
  }

  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    if (reducedMotion(context)) {
      _c.value = 1;
    } else {
      _c.forward();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final delay = (widget.index.clamp(0, 8)) * _step;
    final total = delay + _dur;
    final curve = CurvedAnimation(
      parent: _c,
      curve: Interval(delay / total, 1, curve: IdMetrics.curve),
    );
    return AnimatedBuilder(
      animation: curve,
      child: widget.child,
      builder: (context, child) => Opacity(
        opacity: curve.value,
        child: Transform.translate(
          offset: Offset(0, (1 - curve.value) * widget.lift),
          child: child,
        ),
      ),
    );
  }
}

/// Soft pulse used for loading placeholders. Static with reduced motion.
class Pulse extends StatefulWidget {
  final Widget child;
  const Pulse({super.key, required this.child});

  @override
  State<Pulse> createState() => _PulseState();
}

class _PulseState extends State<Pulse> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1100),
  );
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    if (!reducedMotion(context)) _c.repeat(reverse: true);
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AnimatedBuilder(
    animation: _c,
    child: widget.child,
    builder: (context, child) =>
        Opacity(opacity: 0.55 + 0.45 * _c.value, child: child),
  );
}

/// Page transition: a short fade with a small rise. Used for every route.
class IdPageTransitions extends PageTransitionsBuilder {
  const IdPageTransitions();

  @override
  Widget buildTransitions<T>(
    PageRoute<T> route,
    BuildContext context,
    Animation<double> animation,
    Animation<double> secondaryAnimation,
    Widget child,
  ) {
    if (reducedMotion(context)) return child;
    final curved = CurvedAnimation(parent: animation, curve: IdMetrics.curve);
    final outgoing = CurvedAnimation(
      parent: secondaryAnimation,
      curve: Curves.easeInCubic,
    );
    return FadeTransition(
      opacity: Tween<double>(begin: 0, end: 1).animate(curved),
      child: AnimatedBuilder(
        animation: Listenable.merge([curved, outgoing]),
        child: child,
        builder: (context, child) => Opacity(
          opacity: 1 - 0.35 * outgoing.value,
          child: Transform.translate(
            offset: Offset(0, (1 - curved.value) * 22),
            child: child,
          ),
        ),
      ),
    );
  }
}
