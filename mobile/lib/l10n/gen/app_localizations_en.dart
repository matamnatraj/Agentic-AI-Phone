// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appName => 'Assistant';

  @override
  String get tabHome => 'Home';

  @override
  String get tabAgents => 'Agents';

  @override
  String get tabActivities => 'Activities';

  @override
  String get tabProfile => 'Profile';

  @override
  String greeting(String name) {
    return 'Hi $name, how can I help?';
  }

  @override
  String get askAnything => 'Ask or tell me what to do…';

  @override
  String get suggestions => 'Try';

  @override
  String get suggestPrepareDay => 'Prepare my day for tomorrow';

  @override
  String get suggestReminder => 'Remind me to call Mom tomorrow at 9am';

  @override
  String get suggestRemember =>
      'Remember that I prefer meetings between 11 and 5pm';

  @override
  String get recentConversations => 'Recent conversations';

  @override
  String get noConversations => 'No conversations yet';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count actions waiting for your approval',
      one: '1 action waiting for your approval',
    );
    return '$_temp0';
  }

  @override
  String get review => 'Review';

  @override
  String get send => 'Send';

  @override
  String get speak => 'Speak';

  @override
  String get listening => 'Listening…';

  @override
  String get tapToSpeak => 'Tap the microphone and speak';

  @override
  String get micPermission =>
      'The microphone is used only while you hold this screen open. Nothing is recorded in the background.';

  @override
  String get voiceUnavailable =>
      'Speech recognition isn\'t available on this device.';

  @override
  String get stop => 'Stop';

  @override
  String get cancel => 'Cancel';

  @override
  String get approve => 'Approve';

  @override
  String get reject => 'Decline';

  @override
  String get approveAll => 'Approve all';

  @override
  String get whyThis => 'Why';

  @override
  String get riskLow => 'Low risk';

  @override
  String get riskMedium => 'Needs confirmation';

  @override
  String get riskHigh => 'High risk – review carefully';

  @override
  String get riskCritical => 'Not allowed';

  @override
  String get plan => 'Plan';

  @override
  String get steps => 'Steps';

  @override
  String get result => 'Result';

  @override
  String get cancelTask => 'Cancel task';

  @override
  String get statusPlanning => 'Planning';

  @override
  String get statusAwaiting => 'Waiting for you';

  @override
  String get statusExecuting => 'Working';

  @override
  String get statusCompleted => 'Done';

  @override
  String get statusFailed => 'Failed';

  @override
  String get statusCancelled => 'Cancelled';

  @override
  String get tasks => 'Tasks';

  @override
  String get reminders => 'Reminders';

  @override
  String get history => 'History';

  @override
  String get newTask => 'New task';

  @override
  String get noTasks => 'Nothing to do. Nice!';

  @override
  String get noReminders => 'No reminders scheduled';

  @override
  String get noHistory => 'No agent tasks yet';

  @override
  String get capabilities => 'What I can do';

  @override
  String get integrations => 'Connected services';

  @override
  String get connect => 'Connect';

  @override
  String get disconnect => 'Disconnect';

  @override
  String get connected => 'Connected';

  @override
  String get demoData => 'Using demo data';

  @override
  String get notConnected => 'Not connected';

  @override
  String needsPlan(String plan) {
    return 'Needs $plan';
  }

  @override
  String get onDevice => 'Works from the share button';

  @override
  String get memory => 'Memory';

  @override
  String get memoryHint =>
      'Things you\'ve asked me to remember. You can edit or delete them at any time.';

  @override
  String get memoryEnabled => 'Use memory';

  @override
  String get addMemory => 'Add something to remember';

  @override
  String get clearMemory => 'Delete all memory';

  @override
  String get noMemory => 'Nothing saved yet';

  @override
  String get settings => 'Settings';

  @override
  String get language => 'Language';

  @override
  String get timezone => 'Time zone';

  @override
  String get displayName => 'Name';

  @override
  String get subscription => 'Subscription';

  @override
  String get upgrade => 'Upgrade';

  @override
  String get restorePurchases => 'Restore purchases';

  @override
  String perMonth(int price) {
    return '₹$price/month';
  }

  @override
  String get currentPlan => 'Current plan';

  @override
  String get usageThisMonth => 'This month';

  @override
  String messagesUsed(int used, int limit) {
    return '$used of $limit messages';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$used of $limit agent tasks';
  }

  @override
  String get privacy => 'Privacy & data';

  @override
  String get exportData => 'Export my data';

  @override
  String get exportCopied => 'Your data was copied to the clipboard as JSON.';

  @override
  String get clearHistory => 'Clear conversation history';

  @override
  String get deleteAccount => 'Delete account';

  @override
  String get deleteAccountConfirm =>
      'This permanently deletes your account, conversations, memory and tasks, and disconnects Google. This can\'t be undone.';

  @override
  String get delete => 'Delete';

  @override
  String get signOut => 'Sign out';

  @override
  String get signIn => 'Sign in';

  @override
  String get signInGoogle => 'Continue with Google';

  @override
  String get signInApple => 'Continue with Apple';

  @override
  String get signInEmail => 'Continue with email';

  @override
  String get email => 'Email';

  @override
  String get password => 'Password';

  @override
  String get devSignIn => 'Development sign-in';

  @override
  String get devSignInHint =>
      'Dev builds sign in with a test identity. Production builds use Google, Apple or email.';

  @override
  String get tagline => 'Your phone. Your AI. Your personal agent.';

  @override
  String get shareWhatsApp => 'Share on WhatsApp';

  @override
  String get copy => 'Copy';

  @override
  String get retry => 'Retry';

  @override
  String get somethingWrong => 'Something went wrong';

  @override
  String get quotaReached =>
      'You\'ve reached this month\'s limit for your plan.';

  @override
  String get save => 'Save';

  @override
  String get edit => 'Edit';
}
