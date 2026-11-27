import 'dart:math';

import 'package:flutter/material.dart';

import '../theme.dart';

/// The assistant's presence: a soft gradient orb that breathes, and pulses while listening.
class AssistantOrb extends StatefulWidget {
  const AssistantOrb({super.key, this.size = 120, this.active = false, this.level = 0, this.onTap});

  final double size;
  final bool active;

  /// 0..1 input level while listening, drives the outer ring.
  final double level;
  final VoidCallback? onTap;

  @override
  State<AssistantOrb> createState() => _AssistantOrbState();
}

class _AssistantOrbState extends State<AssistantOrb> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 3));

  @override
  void initState() {
    super.initState();
    // Respect the system "reduce motion" setting.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && !MediaQuery.of(context).disableAnimations) _c.repeat();
    });
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: widget.onTap != null,
      label: widget.active ? 'Listening' : 'Assistant',
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedBuilder(
          animation: _c,
          builder: (context, _) {
            final phase = _c.value * 2 * pi;
            final breathe = 1 + 0.035 * sin(phase);
            final ring = widget.active ? 1.12 + 0.18 * widget.level.clamp(0, 1) : 1.0;
            return SizedBox(
              width: widget.size * 1.4,
              height: widget.size * 1.4,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  if (widget.active)
                    Transform.scale(
                      scale: ring,
                      child: Container(
                        width: widget.size,
                        height: widget.size,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: AppColors.violet.withValues(alpha: .18),
                        ),
                      ),
                    ),
                  Transform.scale(
                    scale: breathe,
                    child: Container(
                      width: widget.size,
                      height: widget.size,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: SweepGradient(
                          transform: GradientRotation(phase),
                          colors: const [AppColors.violet, AppColors.blue, Color(0xFF55D6FF), AppColors.violet],
                        ),
                        boxShadow: [
                          BoxShadow(color: AppColors.violet.withValues(alpha: .35), blurRadius: 32, spreadRadius: 2),
                        ],
                      ),
                      child: Icon(
                        widget.active ? Icons.graphic_eq : Icons.mic_none,
                        color: Colors.white,
                        size: widget.size * .34,
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}
