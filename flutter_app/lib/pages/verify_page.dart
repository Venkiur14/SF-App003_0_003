// verify_page.dart
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../services/api_service.dart';
import 'dart:convert';

class VerifyPage extends StatefulWidget {
  @override
  _VerifyPageState createState() => _VerifyPageState();
}

class _VerifyPageState extends State<VerifyPage> {
  final _controller = TextEditingController();
  final ImagePicker _picker = ImagePicker();
  XFile? _picked;
  bool _loading = false;
  String? _result;
  double? _confidence;

  Future<void> pickImage() async {
    final img = await _picker.pickImage(source: ImageSource.gallery, imageQuality: 85);
    if (img != null) setState(() { _picked = img; });
  }

  Future<void> verify() async {
    final userId = _controller.text.trim();
    if (userId.isEmpty) { ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Enter user id"))); return; }
    if (_picked == null) { ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Pick a test image"))); return; }

    setState(() { _loading = true; _result = null; _confidence = null; });
    final resp = await ApiService.verifyUser(userId, File(_picked!.path));
    setState(() { _loading = false; });
    if (resp['statusCode'] == 200) {
      final decoded = json.decode(resp['body']);
      if (decoded['status'] == 'ok' && decoded['result'] != null) {
        final r = decoded['result'];
        setState(() {
          _result = r['decision'] ?? "Unknown";
          // Use median_sim as confidence if available
          final median = (r['median_sim'] != null) ? (r['median_sim'] as num).toDouble() : null;
          _confidence = median != null ? (median * 100.0) : null;
        });
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Verify failed: ${decoded['detail'] ?? resp['body']}")));
      }
    } else if (resp['statusCode'] == 404) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("User not found / no genuines registered")));
    } else {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Verify failed: ${resp['body']}")));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Verify Signature'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          children: [
            TextField(controller: _controller, decoration: InputDecoration(labelText: "User ID")),
            SizedBox(height: 12),
            ElevatedButton.icon(
              icon: Icon(Icons.image),
              label: Text("Pick test signature image"),
              onPressed: pickImage,
            ),
            if (_picked != null) Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Image.file(File(_picked!.path), height: 50),
            ),
            Spacer(),
            _loading ? CircularProgressIndicator() :
            ElevatedButton(
              onPressed: verify,
              child: Container(padding: EdgeInsets.symmetric(vertical: 12), width: double.infinity, child: Center(child: Text('Verify'))),
            ),
            SizedBox(height: 18),
            if (_result != null) Card(
              child: Padding(
                padding: const EdgeInsets.all(16.0),
                child: Column(
                  children: [
                    Text(_result!, style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: _result == "Genuine" ? Colors.green : Colors.red)),
                    if (_confidence != null) Text("${_confidence!.toStringAsFixed(2)}% confidence", style: TextStyle(fontSize: 14)),
                  ],
                ),
              ),
            )
          ],
        ),
      ),
    );
  }
}
