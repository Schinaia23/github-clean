import 'package:flutter_hbb/desktop/pages/operator_home_page.dart';
import 'package:flutter_hbb/models/peer_model.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final peer = Peer.fromJson({
    'id': '123456789',
    'hostname': 'PC-AMMINISTRAZIONE',
    'alias': 'Reception piano terra',
    'note': 'Postazione fatture',
    'tags': ['Sede Milano'],
  });

  test('finds a copied ID containing spaces', () {
    expect(operatorPeerMatches(peer, ' 123 456 789 '), isTrue);
    expect(operatorPeerMatches(peer, '987 654'), isFalse);
  });

  test('searches hostname and description without case sensitivity', () {
    expect(operatorPeerMatches(peer, 'amministrazione'), isTrue);
    expect(operatorPeerMatches(peer, 'RECEPTION'), isTrue);
    expect(operatorPeerMatches(peer, 'fatture'), isTrue);
    expect(operatorPeerMatches(peer, 'milano'), isTrue);
    expect(operatorPeerMatches(peer, 'magazzino'), isFalse);
  });

  test('empty search includes PCs with missing optional metadata', () {
    final unnamed = Peer.fromJson({'id': '246810'});
    expect(operatorPeerMatches(unnamed, ''), isTrue);
    expect(operatorPeerMatches(unnamed, '  '), isTrue);
    expect(operatorPeerMatches(unnamed, '246'), isTrue);
    expect(operatorPeerMatches(unnamed, 'Reception'), isFalse);
  });
}
