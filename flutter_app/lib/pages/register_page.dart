// register_page.dart
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../services/api_service.dart';

class RegisterPage extends StatefulWidget {
  @override
  _RegisterPageState createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _controller = TextEditingController();
  final ImagePicker _picker = ImagePicker();
  List<XFile>? _picked;
  bool _loading = false;

  Future<void> pickImages() async {
    try {
      final imgs = await _picker.pickMultiImage(imageQuality: 85);
      if (imgs == null) return;
      setState(() {
        _picked = imgs;
      });
    } catch (e) {
      // error
    }
  }

  Future<void> register() async {
    final userId = _controller.text.trim();
    if (userId.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Enter user id")));
      return;
    }
    if (_picked == null || _picked!.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Select images")));
      return;
    }
    setState(() { _loading = true; });
    List<File> files = _picked!.map((x) => File(x.path)).toList();
    final resp = await ApiService.registerUser(userId, files);
    setState(() { _loading = false; });
    if (resp['statusCode'] == 200) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Registered successfully")));
      setState(() { _picked = []; });
    } else {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text("Register failed: ${resp['body']}")));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Register User'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          children: [
            TextField(controller: _controller, decoration: InputDecoration(labelText: "User ID")),
            SizedBox(height: 12),
            ElevatedButton.icon(
              icon: Icon(Icons.photo_library),
              label: Text("Pick multiple signature images"),
              onPressed: pickImages,
            ),
            SizedBox(height: 8),
            if (_picked != null && _picked!.isNotEmpty)
              SizedBox(
                height: 100,
                child: ListView.builder(
                  scrollDirection: Axis.horizontal,
                  itemCount: _picked!.length,
                  itemBuilder: (_, idx) {
                    return Padding(
                      padding: const EdgeInsets.all(6.0),
                      child: Image.file(File(_picked![idx].path)),
                    );
                  },
                ),
              ),
            Spacer(),
            _loading ? CircularProgressIndicator() :
            ElevatedButton(
              onPressed: register,
              child: Container(padding: EdgeInsets.symmetric(vertical: 12), width: double.infinity, child: Center(child: Text('Register'))),
            )
          ],
        ),
      ),
    );
  }
}
