import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';
import '../../common.dart';
import '../../common/widgets/login.dart';
import '../../common/widgets/peer_card.dart';
import '../../models/ab_model.dart';
import '../../models/peer_model.dart';
import '../../models/peer_tab_model.dart';
import '../../models/platform_model.dart';
import 'desktop_setting_page.dart';

bool operatorPeerMatches(Peer peer, String query) {
  final q = query.trim().toLowerCase();
  return q.isEmpty ||
      peer.id.replaceAll(' ', '').contains(q.replaceAll(' ', '')) ||
      [
        peer.hostname,
        peer.alias,
        peer.username,
        peer.note,
        ...peer.tags.map((e) => e.toString())
      ].any((value) => value.toLowerCase().contains(q));
}

class OperatorHomePage extends StatefulWidget {
  const OperatorHomePage({super.key});
  @override
  State<OperatorHomePage> createState() => _OperatorHomePageState();
}

class _OperatorHomePageState extends State<OperatorHomePage> {
  final companySearch = TextEditingController();
  final pcSearch = TextEditingController();
  final directId = TextEditingController();
  final Map<String, String> searches = {};
  final Map<String, bool> online = {};
  final Set<String> favorites = {};
  final List<String> recents = [];
  String? company;
  String filter = 'Tutti';
  bool busy = false;
  String? updated;
  Timer? timer;
  late final Worker accountWorker;
  static const eventKey = 'speddesk-operator-directory';

  @override
  void initState() {
    super.initState();
    _readPreferences();
    platformFFI.registerEventHandler('callback_query_onlines', eventKey,
        (event) async {
      if (!mounted || !gFFI.userModel.isLogin) return;
      final allowed = gFFI.abModel.currentAbPeers.map((p) => p.id).toSet();
      setState(() {
        for (final status in ['onlines', 'offlines']) {
          for (final id in (event[status] ?? '').toString().split(',')) {
            if (allowed.contains(id)) online[id] = status == 'onlines';
          }
        }
      });
    });
    accountWorker = ever(gFFI.userModel.userName, (_) {
      if (!mounted) return;
      setState(() {
        company = null;
        online.clear();
        searches.clear();
        pcSearch.clear();
      });
      _refresh();
    });
    timer = Timer.periodic(const Duration(seconds: 30), (_) {
      if (!mounted) return;
      setState(online.clear);
      _queryOnline();
    });
    Future.microtask(_refresh);
  }

  void _readPreferences() {
    for (final entry in [
      ('speddesk-operator-favorites', favorites),
      ('speddesk-operator-recents', recents)
    ]) {
      try {
        final value = bind.mainGetLocalOption(key: entry.$1);
        if (value.isNotEmpty) {
          final ids = (jsonDecode(value) as List).whereType<String>();
          if (entry.$2 is Set<String>) {
            (entry.$2 as Set<String>).addAll(ids);
          } else {
            (entry.$2 as List<String>).addAll(ids);
          }
        }
      } catch (_) {/* Ignore invalid local display preferences. */}
    }
  }

  Future<void> _refresh({bool quiet = false}) async {
    if (!mounted || busy || !gFFI.userModel.isLogin) return;
    setState(() => busy = true);
    await gFFI.abModel.pullAb(force: ForcePullAb.listAndCurrent, quiet: false);
    if (!mounted) return;
    final model = gFFI.abModel;
    setState(() {
      busy = false;
      if (company != null && !model.addressbooks.containsKey(company))
        company = null;
      if (model.abPullError.value.isEmpty &&
          gFFI.userModel.networkError.isEmpty) {
        final now = TimeOfDay.now();
        updated =
            '${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}';
      }
    });
    _queryOnline();
  }

  void _queryOnline() {
    if (company == null || !gFFI.userModel.isLogin) return;
    final ids = gFFI.abModel.currentAbPeers.map((p) => p.id).toList();
    if (ids.isNotEmpty) bind.queryOnlines(ids: ids);
  }

  Future<void> _select(String name) async {
    if (busy) return;
    if (company != null) searches[company!] = pcSearch.text;
    setState(() {
      company = name;
      busy = true;
      pcSearch.text = searches[name] ?? '';
      online.clear();
    });
    await gFFI.abModel.setCurrentName(name);
    if (!mounted) return;
    setState(() => busy = false);
    _queryOnline();
  }

  void _assist(String id, {Peer? peer}) {
    id = id.replaceAll(RegExp(r'\s+'), '');
    if (id.isEmpty) return;
    setState(() {
      recents.remove(id);
      recents.insert(0, id);
      if (recents.length > 30) recents.removeLast();
    });
    bind.mainSetLocalOption(
        key: 'speddesk-operator-recents', value: jsonEncode(recents));
    if (peer != null) {
      connectInPeerTab(context, peer, PeerTabIndex.ab);
    } else {
      connect(context, id);
    }
  }

  void _favorite(String id) {
    setState(() {
      if (!favorites.remove(id)) favorites.add(id);
    });
    bind.mainSetLocalOption(
        key: 'speddesk-operator-favorites',
        value: jsonEncode(favorites.toList()));
  }

  @override
  void dispose() {
    timer?.cancel();
    accountWorker.dispose();
    platformFFI.unregisterEventHandler('callback_query_onlines', eventKey);
    companySearch.dispose();
    pcSearch.dispose();
    directId.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Obx(() {
        final user = gFFI.userModel;
        final model = gFFI.abModel;
        final loggedIn = user.isLogin;
        final shared = model.addressbooks.entries
            .where((e) => !e.value.isPersonal())
            .map((e) => e.key)
            .toList()
          ..sort();
        final visible = shared
            .where((n) =>
                n.toLowerCase().contains(companySearch.text.toLowerCase()))
            .toList();
        final error = user.networkError.isNotEmpty
            ? user.networkError.value
            : model.abPullError.value;
        final peers = company != null && model.currentName.value == company
            ? model.currentAbPeers
                .where((p) => operatorPeerMatches(p, pcSearch.text))
                .where((p) =>
                    filter == 'Tutti' ||
                    filter == 'Preferiti' && favorites.contains(p.id) ||
                    filter == 'Recenti' && recents.contains(p.id) ||
                    filter == 'Disponibili' && online[p.id] == true)
                .toList()
            : <Peer>[];
        peers.sort((a, b) => filter == 'Recenti'
            ? recents.indexOf(a.id).compareTo(recents.indexOf(b.id))
            : (a.hostname.isEmpty ? a.alias : a.hostname)
                .toLowerCase()
                .compareTo(
                    (b.hostname.isEmpty ? b.alias : b.hostname).toLowerCase()));
        return Material(
            color: Theme.of(context).scaffoldBackgroundColor,
            child: Column(children: [
              Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(children: [
                    const Icon(Icons.support_agent, size: 30),
                    const SizedBox(width: 10),
                    const Expanded(
                        child: Text('SpedDesk Operatore',
                            style: TextStyle(
                                fontSize: 22, fontWeight: FontWeight.w600))),
                    if (loggedIn)
                      Flexible(
                          child: Text(user.userName.value,
                              overflow: TextOverflow.ellipsis)),
                    if (!loggedIn)
                      TextButton.icon(
                          onPressed: loginDialog,
                          icon: const Icon(Icons.login),
                          label: const Text('Accedi')),
                    IconButton(
                        tooltip: 'Aggiorna rubriche',
                        onPressed: loggedIn && !busy ? () => _refresh() : null,
                        icon: const Icon(Icons.refresh)),
                    IconButton(
                        tooltip: 'Impostazioni e account',
                        onPressed: () {
                          if (DesktopSettingPage.tabKeys.isNotEmpty)
                            DesktopSettingPage.switch2page(
                                DesktopSettingPage.tabKeys.first);
                        },
                        icon: const Icon(Icons.settings_outlined)),
                  ])),
              if (busy) const LinearProgressIndicator(minHeight: 2),
              if (error.isNotEmpty)
                Container(
                    width: double.infinity,
                    color: Theme.of(context).colorScheme.errorContainer,
                    padding: const EdgeInsets.all(12),
                    child: Text(
                        'Sincronizzazione non riuscita: $error. Usa Aggiorna per riprovare.')),
              if (!loggedIn)
                Expanded(
                    child: Column(children: [
                  const Expanded(
                      child: Center(
                          child: Text(
                              'Accedi al tuo account CortenDesk per vedere le aziende e i loro PC.'))),
                  Padding(
                      padding: const EdgeInsets.all(16),
                      child: Row(children: [
                        Expanded(
                            child: TextField(
                                controller: directId,
                                onSubmitted: _assist,
                                decoration: const InputDecoration(
                                    labelText: 'ID del PC',
                                    hintText: 'Collegamento diretto'))),
                        const SizedBox(width: 12),
                        ElevatedButton(
                            onPressed: () => _assist(directId.text),
                            child: const Text('Assisti')),
                      ])),
                ]))
              else
                Expanded(
                    child: LayoutBuilder(
                        builder: (context, size) => Row(children: [
                              SizedBox(
                                  width: size.maxWidth < 750 ? 180 : 240,
                                  child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.stretch,
                                      children: [
                                        const Padding(
                                            padding: EdgeInsets.fromLTRB(
                                                16, 8, 16, 8),
                                            child: Text('AZIENDE',
                                                style: TextStyle(
                                                    fontWeight:
                                                        FontWeight.bold))),
                                        Padding(
                                            padding: const EdgeInsets.symmetric(
                                                horizontal: 12),
                                            child: TextField(
                                                controller: companySearch,
                                                onChanged: (_) =>
                                                    setState(() {}),
                                                decoration: const InputDecoration(
                                                    prefixIcon:
                                                        Icon(Icons.search),
                                                    hintText: 'Cerca azienda',
                                                    border:
                                                        OutlineInputBorder()))),
                                        Expanded(
                                            child: shared.isEmpty && !busy
                                                ? const Padding(
                                                    padding: EdgeInsets.all(16),
                                                    child: Text(
                                                        'Nessuna azienda disponibile. Crea o condividi una rubrica in CortenDesk.'))
                                                : ListView(children: [
                                                    for (final name in visible)
                                                      ListTile(
                                                          selected:
                                                              company == name,
                                                          leading: const Icon(Icons
                                                              .business_outlined),
                                                          title: Text(name),
                                                          onTap: () =>
                                                              _select(name))
                                                  ])),
                                        if (model.addressbooks.values
                                            .any((b) => b.isPersonal()))
                                          ListTile(
                                              leading: const Icon(
                                                  Icons.person_outline),
                                              title: const Text(
                                                  'Rubrica personale'),
                                              onTap: () => _select(model
                                                  .addressbooks.entries
                                                  .firstWhere((e) =>
                                                      e.value.isPersonal())
                                                  .key)),
                                        Padding(
                                            padding: const EdgeInsets.all(12),
                                            child: Text(
                                                error.isNotEmpty
                                                    ? 'Dati non aggiornati'
                                                    : updated == null
                                                        ? 'Aggiornamento in corso'
                                                        : 'Rubriche aggiornate alle $updated',
                                                style: Theme.of(context)
                                                    .textTheme
                                                    .bodySmall)),
                                      ])),
                              const VerticalDivider(width: 1),
                              Expanded(
                                  child: Padding(
                                      padding: const EdgeInsets.all(16),
                                      child: Column(
                                          crossAxisAlignment:
                                              CrossAxisAlignment.stretch,
                                          children: [
                                            Text(
                                                company ??
                                                    'Seleziona un’azienda',
                                                style: const TextStyle(
                                                    fontSize: 22,
                                                    fontWeight:
                                                        FontWeight.w600)),
                                            const SizedBox(height: 12),
                                            TextField(
                                                controller: pcSearch,
                                                onChanged: (_) =>
                                                    setState(() {}),
                                                decoration: const InputDecoration(
                                                    prefixIcon:
                                                        Icon(Icons.search),
                                                    hintText:
                                                        'Cerca nome PC, ID o descrizione',
                                                    border:
                                                        OutlineInputBorder())),
                                            const SizedBox(height: 8),
                                            Wrap(spacing: 8, children: [
                                              for (final value in [
                                                'Tutti',
                                                'Disponibili',
                                                'Preferiti',
                                                'Recenti'
                                              ])
                                                ChoiceChip(
                                                    label: Text(value),
                                                    selected: filter == value,
                                                    onSelected: (_) => setState(
                                                        () => filter = value))
                                            ]),
                                            const SizedBox(height: 8),
                                            Expanded(
                                                child: company == null
                                                    ? const Center(
                                                        child: Text(
                                                            'Scegli l’azienda a sinistra per trovare il PC da assistere.'))
                                                    : peers.isEmpty && !busy
                                                        ? Center(
                                                            child: Text(pcSearch
                                                                        .text
                                                                        .isNotEmpty ||
                                                                    filter !=
                                                                        'Tutti'
                                                                ? 'Nessun PC corrisponde alla ricerca.'
                                                                : 'Questa rubrica non contiene PC.'))
                                                        : LayoutBuilder(
                                                            builder: (context,
                                                                    constraints) =>
                                                                SingleChildScrollView(
                                                                    child: SingleChildScrollView(
                                                                        scrollDirection: Axis.horizontal,
                                                                        child: SizedBox(
                                                                            width: math.max(760.0, constraints.maxWidth),
                                                                            child: DataTable(columnSpacing: 16, columns: const [
                                                                              DataColumn(label: Text('')),
                                                                              DataColumn(label: Text('Nome PC')),
                                                                              DataColumn(label: Text('ID')),
                                                                              DataColumn(label: Text('Descrizione')),
                                                                              DataColumn(label: Text('Disponibilità')),
                                                                              DataColumn(label: Text('')),
                                                                            ], rows: [
                                                                              for (final peer in peers)
                                                                                DataRow(cells: [
                                                                                  DataCell(IconButton(tooltip: 'Preferito', onPressed: () => _favorite(peer.id), icon: Icon(favorites.contains(peer.id) ? Icons.star : Icons.star_border))),
                                                                                  DataCell(
                                                                                      SizedBox(
                                                                                          width: 160,
                                                                                          child: Text(
                                                                                              peer.hostname.isNotEmpty
                                                                                                  ? peer.hostname
                                                                                                  : peer.alias.isNotEmpty
                                                                                                      ? peer.alias
                                                                                                      : 'PC senza nome',
                                                                                              maxLines: 2,
                                                                                              overflow: TextOverflow.ellipsis)),
                                                                                      onDoubleTap: () => _assist(peer.id, peer: peer)),
                                                                                  DataCell(Row(mainAxisSize: MainAxisSize.min, children: [
                                                                                    SelectableText(peer.id),
                                                                                    IconButton(tooltip: 'Copia ID', icon: const Icon(Icons.copy, size: 16), onPressed: () => Clipboard.setData(ClipboardData(text: peer.id)))
                                                                                  ])),
                                                                                  DataCell(SizedBox(
                                                                                      width: 170,
                                                                                      child: Text(
                                                                                          [
                                                                                            if (peer.alias.isNotEmpty && peer.alias != peer.hostname) peer.alias,
                                                                                            if (peer.note.isNotEmpty) peer.note
                                                                                          ].join(' · '),
                                                                                          maxLines: 2,
                                                                                          overflow: TextOverflow.ellipsis))),
                                                                                  DataCell(Text(online[peer.id] == null
                                                                                      ? 'Da verificare'
                                                                                      : online[peer.id]!
                                                                                          ? 'Online'
                                                                                          : 'Offline')),
                                                                                  DataCell(ElevatedButton(onPressed: () => _assist(peer.id, peer: peer), child: const Text('Assisti'))),
                                                                                ])
                                                                            ])))))),
                                            const Divider(),
                                            Row(children: [
                                              Expanded(
                                                  child: TextField(
                                                      controller: directId,
                                                      onSubmitted: _assist,
                                                      decoration: const InputDecoration(
                                                          labelText:
                                                              'Collegati tramite ID',
                                                          hintText:
                                                              'Anche se il PC non è ancora in rubrica',
                                                          prefixIcon: Icon(
                                                              Icons.tag)))),
                                              const SizedBox(width: 12),
                                              ElevatedButton(
                                                  onPressed: () =>
                                                      _assist(directId.text),
                                                  child:
                                                      const Text('Collegati'))
                                            ]),
                                          ]))),
                            ]))),
            ]));
      });
}
