// home_page.dart
import 'package:flutter/material.dart';
import 'register_page.dart';
import 'verify_page.dart';

class HomePage extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Signature Verifier'),
        centerTitle: true,
      ),
      body: Padding(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            SizedBox(height: 8),
            ElevatedButton.icon(
              icon: Icon(Icons.person_add_alt_1),
              label: Text('Register User'),
              style: ElevatedButton.styleFrom(minimumSize: Size.fromHeight(48)),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => RegisterPage())),
            ),
            SizedBox(height: 20),
            ElevatedButton.icon(
              icon: Icon(Icons.verified_user),
              label: Text('Verify Signature'),
              style: ElevatedButton.styleFrom(minimumSize: Size.fromHeight(48)),
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => VerifyPage())),
            ),
          ],
        ),
      ),
    );
  }
}
