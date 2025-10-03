// api_service.dart
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:path/path.dart' as path;

class ApiService {
  // CHANGE THIS to your laptop IP where FastAPI runs
  // Example: "http://192.168.1.100:8000"
  static const String BASE_URL = "http://10.127.153.171:8000";

  static Future<Map<String, dynamic>> registerUser(String userId, List<File> images) async {
    var uri = Uri.parse("$BASE_URL/register");
    var request = http.MultipartRequest('POST', uri);
    request.fields['user_id'] = userId;
    for (var img in images) {
      var stream = http.ByteStream(img.openRead());
      var length = await img.length();
      var multipartFile = http.MultipartFile('images', stream, length, filename: path.basename(img.path));
      request.files.add(multipartFile);
    }
    var resp = await request.send();
    var body = await resp.stream.bytesToString();
    return {"statusCode": resp.statusCode, "body": body};
  }

  static Future<Map<String, dynamic>> verifyUser(String userId, File testImage) async {
    var uri = Uri.parse("$BASE_URL/verify");
    var request = http.MultipartRequest('POST', uri);
    request.fields['user_id'] = userId;
    var stream = http.ByteStream(testImage.openRead());
    var length = await testImage.length();
    var mfile = http.MultipartFile('test_image', stream, length, filename: path.basename(testImage.path));
    request.files.add(mfile);
    var resp = await request.send();
    var body = await resp.stream.bytesToString();
    return {"statusCode": resp.statusCode, "body": body};
  }
}
