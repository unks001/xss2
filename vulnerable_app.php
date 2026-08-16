<?php
// vulnerable_app.php - A deliberately insecure application

// Database setup (SQLite for simplicity)
$db = new SQLite3('xss_lab.db');
$db->exec("CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    content TEXT,
    author TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)");

$db->exec("CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    password TEXT,
    role TEXT,
    csrf_token TEXT
)");

// Create admin user (for privilege escalation)
$db->exec("INSERT OR IGNORE INTO users (username, password, role, csrf_token) 
           VALUES ('admin', 'admin123', 'admin', '" . bin2hex(random_bytes(16)) . "')");

// File upload directory
if (!file_exists('uploads')) {
    mkdir('uploads', 0777, true);
}

// Handle POST requests
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    // File upload functionality (VULNERABLE - no validation)
    if (isset($_FILES['shell'])) {
        $target_file = 'uploads/' . basename($_FILES['shell']['name']);
        move_uploaded_file($_FILES['shell']['tmp_name'], $target_file);
        echo "<div class='success'>File uploaded! Check uploads directory.</div>";
    }
    
    // Comment submission (VULNERABLE - no sanitization)
    if (isset($_POST['comment'])) {
        $content = $_POST['comment'];
        $author = $_POST['author'] ?? 'Anonymous';
        
        // Store directly - XSS vulnerability!
        $stmt = $db->prepare("INSERT INTO posts (title, content, author) VALUES (?, ?, ?)");
        $stmt->bindValue(1, 'New Post', SQLITE3_TEXT);
        $stmt->bindValue(2, $content, SQLITE3_TEXT);
        $stmt->bindValue(3, $author, SQLITE3_TEXT);
        $stmt->execute();
        
        echo "<div class='success'>Comment posted!</div>";
    }
}

// Handle GET requests (display posts)
$posts = $db->query("SELECT * FROM posts ORDER BY created_at DESC");
?>
<!DOCTYPE html>
<html>
<head>
    <title>Vulnerable Lab</title>
    <style>
        body { font-family: Arial; max-width: 800px; margin: 0 auto; padding: 20px; }
        .post { border: 1px solid #ccc; padding: 10px; margin: 10px 0; }
        .admin-panel { background: #f0f0f0; padding: 15px; border-radius: 5px; }
        .success { color: green; }
        input, textarea { width: 100%; padding: 5px; margin: 5px 0; }
        form { margin: 20px 0; }
        .csrf-token { display: none; }
    </style>
</head>
<body>
    <h1>Vulnerable Discussion Board</h1>
    
    <!-- Display CSRF token for admin (visible to XSS) -->
    <?php
    $admin = $db->querySingle("SELECT csrf_token FROM users WHERE role='admin'", true);
    if ($admin) {
        echo "<div class='csrf-token' id='csrf-token'>" . $admin['csrf_token'] . "</div>";
    }
    ?>
    
    <div class="admin-panel">
        <h2>Admin Panel</h2>
        <form action="" method="POST" enctype="multipart/form-data" id="uploadForm">
            <h3>Upload File (Admin Only)</h3>
            <input type="file" name="shell" id="shell">
            <input type="hidden" name="csrf_token" id="csrf_token_input" 
                   value="<?php echo $admin ? $admin['csrf_token'] : ''; ?>">
            <button type="submit">Upload</button>
        </form>
        
        <form action="" method="POST" id="adminCommentForm">
            <h3>Post Comment (Admin Only)</h3>
            <input type="text" name="author" placeholder="Author" value="Admin">
            <textarea name="comment" placeholder="Your comment..."></textarea>
            <input type="hidden" name="csrf_token" value="<?php echo $admin ? $admin['csrf_token'] : ''; ?>">
            <button type="submit">Post</button>
        </form>
    </div>
    
    <h2>Public Comments</h2>
    <?php while ($post = $posts->fetchArray(SQLITE3_ASSOC)): ?>
        <div class="post">
            <strong><?php echo htmlspecialchars($post['author']); ?></strong> said:
            <p><?php echo $post['content']; ?></p>
            <small><?php echo $post['created_at']; ?></small>
        </div>
    <?php endwhile; ?>
    
    <form action="" method="POST">
        <h3>Post a Comment</h3>
        <input type="text" name="author" placeholder="Your name">
        <textarea name="comment" placeholder="Your comment..."></textarea>
        <button type="submit">Post Comment</button>
    </form>
</body>
</html>
