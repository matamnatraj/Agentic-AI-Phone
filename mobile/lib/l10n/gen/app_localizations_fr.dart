// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for French (`fr`).
class AppLocalizationsFr extends AppLocalizations {
  AppLocalizationsFr([String locale = 'fr']) : super(locale);

  @override
  String get appName => 'Assistant';

  @override
  String get tabHome => 'Accueil';

  @override
  String get tabAgents => 'Agents';

  @override
  String get tabActivities => 'Activités';

  @override
  String get tabProfile => 'Profil';

  @override
  String greeting(String name) {
    return 'Bonjour $name, comment puis-je vous aider ?';
  }

  @override
  String get askAnything => 'Posez une question ou dites-moi quoi faire…';

  @override
  String get suggestions => 'Essayez';

  @override
  String get suggestPrepareDay => 'Prépare ma journée de demain';

  @override
  String get suggestReminder => 'Rappelle-moi d\'appeler maman demain à 9 h';

  @override
  String get suggestRemember =>
      'Souviens-toi que je préfère les réunions entre 11 h et 17 h';

  @override
  String get recentConversations => 'Conversations récentes';

  @override
  String get noConversations => 'Aucune conversation pour l\'instant';

  @override
  String pendingApprovals(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count actions attendent votre accord',
      one: '1 action attend votre accord',
    );
    return '$_temp0';
  }

  @override
  String get review => 'Examiner';

  @override
  String get send => 'Envoyer';

  @override
  String get speak => 'Parler';

  @override
  String get listening => 'J\'écoute…';

  @override
  String get tapToSpeak => 'Touchez le micro et parlez';

  @override
  String get micPermission =>
      'Le micro n\'est utilisé que lorsque cet écran est ouvert. Rien n\'est enregistré en arrière-plan.';

  @override
  String get voiceUnavailable =>
      'La reconnaissance vocale n\'est pas disponible sur cet appareil.';

  @override
  String get stop => 'Arrêter';

  @override
  String get cancel => 'Annuler';

  @override
  String get approve => 'Approuver';

  @override
  String get reject => 'Refuser';

  @override
  String get approveAll => 'Tout approuver';

  @override
  String get whyThis => 'Pourquoi';

  @override
  String get riskLow => 'Risque faible';

  @override
  String get riskMedium => 'Confirmation requise';

  @override
  String get riskHigh => 'Risque élevé – vérifiez attentivement';

  @override
  String get riskCritical => 'Non autorisé';

  @override
  String get plan => 'Plan';

  @override
  String get steps => 'Étapes';

  @override
  String get result => 'Résultat';

  @override
  String get cancelTask => 'Annuler la tâche';

  @override
  String get statusPlanning => 'Planification';

  @override
  String get statusAwaiting => 'En attente de vous';

  @override
  String get statusExecuting => 'En cours';

  @override
  String get statusCompleted => 'Terminé';

  @override
  String get statusFailed => 'Échec';

  @override
  String get statusCancelled => 'Annulé';

  @override
  String get tasks => 'Tâches';

  @override
  String get reminders => 'Rappels';

  @override
  String get history => 'Historique';

  @override
  String get newTask => 'Nouvelle tâche';

  @override
  String get noTasks => 'Rien à faire. Parfait !';

  @override
  String get noReminders => 'Aucun rappel prévu';

  @override
  String get noHistory => 'Aucune tâche d\'agent pour l\'instant';

  @override
  String get capabilities => 'Ce que je sais faire';

  @override
  String get integrations => 'Services connectés';

  @override
  String get connect => 'Connecter';

  @override
  String get disconnect => 'Déconnecter';

  @override
  String get connected => 'Connecté';

  @override
  String get demoData => 'Données de démonstration';

  @override
  String get notConnected => 'Non connecté';

  @override
  String needsPlan(String plan) {
    return 'Nécessite $plan';
  }

  @override
  String get onDevice => 'Fonctionne via le bouton Partager';

  @override
  String get memory => 'Mémoire';

  @override
  String get memoryHint =>
      'Ce que vous m\'avez demandé de retenir. Vous pouvez le modifier ou le supprimer à tout moment.';

  @override
  String get memoryEnabled => 'Utiliser la mémoire';

  @override
  String get addMemory => 'Ajouter quelque chose à retenir';

  @override
  String get clearMemory => 'Effacer toute la mémoire';

  @override
  String get noMemory => 'Rien d\'enregistré pour l\'instant';

  @override
  String get settings => 'Réglages';

  @override
  String get language => 'Langue';

  @override
  String get timezone => 'Fuseau horaire';

  @override
  String get displayName => 'Nom';

  @override
  String get subscription => 'Abonnement';

  @override
  String get upgrade => 'Mettre à niveau';

  @override
  String get restorePurchases => 'Restaurer les achats';

  @override
  String perMonth(int price) {
    return '₹$price/mois';
  }

  @override
  String get currentPlan => 'Plan actuel';

  @override
  String get usageThisMonth => 'Ce mois-ci';

  @override
  String messagesUsed(int used, int limit) {
    return '$used sur $limit messages';
  }

  @override
  String runsUsed(int used, int limit) {
    return '$used sur $limit tâches d\'agent';
  }

  @override
  String get privacy => 'Confidentialité et données';

  @override
  String get exportData => 'Exporter mes données';

  @override
  String get exportCopied =>
      'Vos données ont été copiées dans le presse-papiers au format JSON.';

  @override
  String get clearHistory => 'Effacer l\'historique des conversations';

  @override
  String get deleteAccount => 'Supprimer le compte';

  @override
  String get deleteAccountConfirm =>
      'Cela supprime définitivement votre compte, vos conversations, votre mémoire et vos tâches, et déconnecte Google. Action irréversible.';

  @override
  String get delete => 'Supprimer';

  @override
  String get signOut => 'Se déconnecter';

  @override
  String get signIn => 'Se connecter';

  @override
  String get signInGoogle => 'Continuer avec Google';

  @override
  String get signInApple => 'Continuer avec Apple';

  @override
  String get signInEmail => 'Continuer avec l\'e-mail';

  @override
  String get email => 'E-mail';

  @override
  String get password => 'Mot de passe';

  @override
  String get devSignIn => 'Connexion de développement';

  @override
  String get devSignInHint =>
      'Les versions de développement utilisent une identité de test. En production : Google, Apple ou e-mail.';

  @override
  String get tagline => 'Votre téléphone. Votre IA. Votre agent personnel.';

  @override
  String get shareWhatsApp => 'Partager sur WhatsApp';

  @override
  String get copy => 'Copier';

  @override
  String get retry => 'Réessayer';

  @override
  String get somethingWrong => 'Une erreur s\'est produite';

  @override
  String get quotaReached =>
      'Vous avez atteint la limite mensuelle de votre plan.';

  @override
  String get save => 'Enregistrer';

  @override
  String get edit => 'Modifier';
}
