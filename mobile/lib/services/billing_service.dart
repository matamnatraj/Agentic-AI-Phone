import 'dart:async';
import 'dart:io' show Platform;

import 'package:in_app_purchase/in_app_purchase.dart';

import '../api/api_client.dart';

/// Store product ids; must match backend app/plans.py and the store consoles.
const monthlyProducts = {'starter': 'starter_monthly', 'pro': 'pro_monthly', 'premium': 'premium_monthly'};

/// Purchases go through Google Play Billing / StoreKit 2. The plan is granted only after the
/// backend verifies the purchase (POST /v1/subscriptions/verify); the app never trusts itself.
abstract class BillingService {
  Future<void> init(ApiClient api, void Function(String plan) onPlanChanged);
  Future<Map<String, String>> prices();
  Future<void> buy(String productId);
  Future<void> restore();
  void dispose();
}

class StoreBillingService implements BillingService {
  final _iap = InAppPurchase.instance;
  StreamSubscription<List<PurchaseDetails>>? _sub;
  late ApiClient _api;
  late void Function(String) _onPlan;
  final Map<String, ProductDetails> _products = {};

  String get _platform => Platform.isIOS ? 'app_store' : 'google_play';

  @override
  Future<void> init(ApiClient api, void Function(String plan) onPlanChanged) async {
    _api = api;
    _onPlan = onPlanChanged;
    if (!await _iap.isAvailable()) return;
    _sub = _iap.purchaseStream.listen(_handle);
    final res = await _iap.queryProductDetails(monthlyProducts.values.toSet());
    for (final p in res.productDetails) {
      _products[p.id] = p;
    }
  }

  @override
  Future<Map<String, String>> prices() async => {for (final p in _products.values) p.id: p.price};

  @override
  Future<void> buy(String productId) async {
    final product = _products[productId];
    if (product == null) throw StateError('Product $productId is not available in this store');
    await _iap.buyNonConsumable(purchaseParam: PurchaseParam(productDetails: product));
  }

  @override
  Future<void> restore() => _iap.restorePurchases();

  Future<void> _handle(List<PurchaseDetails> purchases) async {
    for (final p in purchases) {
      if (p.status == PurchaseStatus.purchased || p.status == PurchaseStatus.restored) {
        try {
          final sub = await _api.verifyPurchase(
            platform: _platform,
            productId: p.productID,
            token: p.verificationData.serverVerificationData,
          );
          _onPlan(sub.plan);
        } on ApiException {
          // Leave the transaction open; the store re-delivers it and we verify again.
          continue;
        }
      }
      if (p.pendingCompletePurchase) await _iap.completePurchase(p);
    }
  }

  @override
  void dispose() => _sub?.cancel();
}

/// Development builds: buys a plan with a dev token (backend BILLING_MODE=dev only).
class DevBillingService implements BillingService {
  late ApiClient _api;
  late void Function(String) _onPlan;

  @override
  Future<void> init(ApiClient api, void Function(String plan) onPlanChanged) async {
    _api = api;
    _onPlan = onPlanChanged;
  }

  @override
  Future<Map<String, String>> prices() async => {};

  @override
  Future<void> buy(String productId) async {
    final sub = await _api.verifyPurchase(
      platform: 'google_play',
      productId: productId,
      token: 'dev-purchase:${_api.newIdempotencyKey()}',
    );
    _onPlan(sub.plan);
  }

  @override
  Future<void> restore() async {}

  @override
  void dispose() {}
}
