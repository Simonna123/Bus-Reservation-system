from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from functools import wraps

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Change to a strong secret key for production

# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host='localhost',
        user='root',
        password='sim123',
        database='bus_res_db'
    )

# Decorator for admin access
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or not session.get('is_admin'):
            flash('You need to be logged in as admin to access this page.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/images/<path:filename>')
def serve_image(filename):
    return send_from_directory('images', filename)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Fetch the user details from the users table
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()

        if user:
            # Admin login logic (fixed plain-text password)
            if user['username'] == 'admin':
                if password == 'admin123':  # Plain text password check for admin
                    session['user_id'] = user['id']
                    session['username'] = user['username']
                    session['is_admin'] = True
                    return redirect(url_for('admin_dashboard'))
                else:
                    flash('Invalid admin password.', 'danger')
            
            # Non-admin users (temporary plain-text password check for debugging)
            else:
                # Temporarily using plain-text check for non-admin users
                if user['password'] == password:  # Plain text password check
                    session['user_id'] = user['id']
                    session['username'] = user['username']
                    session['is_admin'] = user['is_admin']
                    return redirect(url_for('user_dashboard'))
                else:
                    flash('Invalid credentials.', 'danger')

        else:
            flash('Username not found.', 'danger')

        cursor.close()
        conn.close()

    return render_template('login.html')



@app.route('/view_all_feedback')
@admin_required  # If it's admin-only
def view_all_feedback():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT id, user_id, content, created_at FROM feedback")  # Fetch feedback content
    feedbacks = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template('view_all_feedback.html', feedbacks=feedbacks)
    


@app.route('/admin/view_users')
@admin_required
def view_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Selecting only the existing columns in the users table
        cursor.execute("SELECT id, username, is_admin FROM users")
        users = cursor.fetchall()
        return render_template('view_users.html', users=users)  # Pass users to the template
    except Exception as e:
        flash('An error occurred while fetching users.', 'error')
        return redirect(url_for('admin_dashboard'))
    finally:
        cursor.close()
        conn.close()


@app.route('/admin/view_user/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        conn.commit()  # Commit the changes
        flash('User deleted successfully!', 'success')
    except Exception as e:
        conn.rollback()  # Rollback in case of error
        flash('An error occurred while deleting the user.', 'error')
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for('view_users'))  # Redirect back to the users view



# Route to give feedback
@app.route('/give_feedback', methods=['GET', 'POST'])
def give_feedback():
    if request.method == 'POST':
        feedback_text = request.form.get('feedback_text')  # Use .get() to avoid KeyError
        user_id = session.get('user_id')  # Assuming you're storing the user ID in session

        if feedback_text:  # Check if feedback text is provided
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                # Insert the feedback into the database
                cursor.execute("INSERT INTO feedback (content, user_id) VALUES (%s, %s)", (feedback_text, user_id))
                conn.commit()  # Commit the changes
                flash('Feedback submitted successfully!', 'success')
            except Exception as e:
                conn.rollback()  # Rollback in case of error
                flash(f'An error occurred while submitting feedback: {str(e)}', 'error')
            finally:
                cursor.close()
                conn.close()
        else:
            flash('Feedback cannot be empty.', 'error')

    return render_template('give_feedback.html')  # Render the feedback form



@app.route('/search_reservations', methods=['GET', 'POST'])
def search_reservations():
    reservations = []
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        bus_id = request.form.get('bus_id')

        # Debugging output
        print("User ID:", user_id)
        print("Bus ID:", bus_id)

        # Construct the query based on provided inputs
        query = "SELECT * FROM reservations WHERE 1=1"  # Start with a base query
        params = []

        if user_id:
            query += " AND user_id = %s"
            params.append(user_id)

        if bus_id:
            query += " AND bus_id = %s"
            params.append(bus_id)

        # Debugging output
        print("Executing query:", query)
        print("With parameters:", params)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params)
        reservations = cursor.fetchall()
        cursor.close()
        conn.close()

        # Debugging output
        print("Reservations found:", reservations)

    return render_template('search_reservations.html', reservations=reservations)



@app.route('/view_feedback', methods=['GET', 'POST'])
def view_feedback():
    user_id = session.get('user_id')  # Ensure user_id is obtained from session
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        feedback_id = request.form.get('feedback_id')  # Get the feedback ID from the form

        if feedback_id:
            try:
                # Execute the delete statement
                cursor.execute("DELETE FROM feedback WHERE id = %s AND user_id = %s", (feedback_id, user_id))
                conn.commit()
                flash('Feedback deleted successfully!', 'success')  # Notify the user
            except Exception as e:
                conn.rollback()  # Rollback in case of error
                flash('An error occurred while deleting feedback.', 'error')

    # Fetch feedbacks for the user
    cursor.execute("SELECT * FROM feedback WHERE user_id = %s", (user_id,))
    feedbacks = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('view_feedback.html', feedbacks=feedbacks)



@app.route('/add_reservation', methods=['GET', 'POST'])
def add_reservation():
    if request.method == 'POST':
        try:
            bus_id = request.form['bus_id']  # Fetch the selected bus ID
            reservation_name = request.form['reservation_name']  # Fetch the reservation name

            # Database connection
            connection = get_db_connection()
            cursor = connection.cursor()

            # Insert the reservation into the database
            cursor.execute("INSERT INTO reservations (reservation_name, bus_id, user_id) VALUES (%s, %s, %s)",
                           (reservation_name, bus_id, session['user_id']))
            connection.commit()  # Commit the transaction

            flash("Reservation added successfully!", "success")
        except mysql.connector.Error as err:
            flash(f"Database error: {err}", "danger")
        except Exception as e:
            flash(f"An error occurred: {e}", "danger")
        finally:
            cursor.close()
            connection.close()
            return redirect(url_for('user_dashboard'))  # Redirect after successful submission

    else:
        # Fetch available buses to display in the dropdown
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT id, bus_number, destination, time FROM buses")  # Fetch all bus details
        buses = cursor.fetchall()
        cursor.close()
        connection.close()

        return render_template('add_reservation.html', buses=buses)  # Pass bus details to the template




@app.route('/delete_reservation', methods=['POST'])
def delete_reservation():
    # Get the reservation ID from the form data
    reservation_id = request.form.get('reservation_id')

    # Ensure that the reservation_id is provided
    if not reservation_id:
        flash("No reservation ID provided.", "danger")
        return redirect(url_for('user_dashboard'))  # Redirect or handle as appropriate

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM reservations WHERE id = %s AND user_id = %s", 
                       (reservation_id, session['user_id']))
        conn.commit()
        cursor.close()
        flash("Reservation deleted successfully.", "success")
    except Exception as e:
        flash("An error occurred while deleting the reservation.", "danger")

    return redirect(url_for('view_reservations_user'))  # Redirect to view reservations after deletion

@app.route('/view_buses_admin')
@admin_required
def view_buses_admin():
    # Logic to fetch buses data from the database
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM buses")
    buses_list = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('view_buses_admin.html', buses=buses_list)


@app.route('/logout')
def logout():
    # Logic to log out the user (e.g., clearing the session)
    session.clear()
    return redirect(url_for('login')) 




# Ensure you have proper routes for dashboards
@app.route('/admin_dashboard')
def admin_dashboard():
    if 'is_admin' in session and session['is_admin']:
        return render_template('admin_dashboard.html')
    else:
        return redirect(url_for('login'))

@app.route('/user_dashboard')
def user_dashboard():
    if 'user_id' in session and not session.get('is_admin', False):
        return render_template('user_dashboard.html')
    else:
        return redirect(url_for('login'))

# Home route
@app.route('/')
def home():
    return redirect(url_for('login'))

# Register route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('INSERT INTO users (username, password) VALUES (%s, %s)', (username, password))
            conn.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except mysql.connector.Error as err:
            flash('Error: {}'.format(err), 'danger')
        finally:
            cursor.close()
            conn.close()

    return render_template('register.html')

@app.route('/view_info_all_reservations', methods=['GET'])
@admin_required
def view_info_all_reservations():
    # Get database connection
    conn = get_db_connection()
    cursor = conn.cursor()

    # Execute the already existing query from SQL
    cursor.execute('''
        SELECT r.id AS reservation_id, r.reservation_name, b.bus_number, b.destination, b.time, u.username
        FROM reservations r
        JOIN buses b ON r.bus_id = b.id
        JOIN users u ON r.user_id = u.id
        ORDER BY b.bus_number;
    ''')

    # Fetch all results
    reservations = cursor.fetchall()

    # Print the reservations for debugging
    print(reservations)

    # Close the cursor and connection
    cursor.close()
    conn.close()

    # Render the template with fetched data
    return render_template('view_info_all_reservations.html', reservations=reservations)



@app.route('/total_reservations_per_bus', methods=['GET'])
@admin_required
def total_reservations_per_bus():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Aggregate query: Count total reservations per bus
    cursor.execute('''
        SELECT bus_id, COUNT(id) AS total_reservations
        FROM reservations
        GROUP BY bus_id;
    ''')
    reservations = cursor.fetchall()
    
    cursor.close()
    conn.close()

    return render_template('total_reservations_per_bus.html', reservations=reservations)

@app.route('/users_with_multiple_reservations', methods=['GET'])
@admin_required
def users_with_multiple_reservations():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Nested query: Users who made more than one reservation
    cursor.execute('''
        SELECT username 
        FROM users 
        WHERE id IN (
            SELECT user_id 
            FROM reservations 
            GROUP BY user_id 
            HAVING COUNT(id) > 1
        );
    ''')
    users = cursor.fetchall()
    
    cursor.close()
    conn.close()

    return render_template('users_with_multiple_reservations.html', users=users)


@app.route('/view_buses')
def view_buses():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute('SELECT * FROM buses')
        buses = cursor.fetchall()
    except mysql.connector.Error as err:
        flash('Error fetching buses: {}'.format(err), 'danger')
        buses = []
    finally:
        cursor.close()
        conn.close()

    return render_template('view_buses.html', buses=buses)
from flask import render_template, request, flash, redirect, url_for
import mysql.connector


@app.route('/add_bus', methods=['GET', 'POST'])
@admin_required
def add_bus():
    error_message = None  # Initialize error message
    if request.method == 'POST':
        bus_number = request.form['bus_number']
        destination = request.form['destination']
        bus_time = request.form['time']

        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            # Attempt to call the procedure to insert the bus
            cursor.callproc('AddBus', (bus_number, destination, bus_time))
            conn.commit()

            # If successfully added, flash success message
            flash('Bus added successfully!', 'success')

        except mysql.connector.Error as err:
            # Log the error to debug if the issue is with the trigger or something else
            print(f"Error occurred: {err}")

            # Check if the error relates to duplicate bus number
            if 'Duplicate bus number' in str(err):
                error_message = 'Duplicate bus number is not allowed.'
            else:
                error_message = f'Error: {err}'

        finally:
            cursor.close()
            conn.close()

        # If there's an error, render the same page with the error message
        if error_message:
            return render_template('add_bus.html', error_message=error_message)

        # Redirect to the dashboard on successful addition
        return redirect(url_for('admin_dashboard'))

    # Render page without error message on GET request
    return render_template('add_bus.html')


 



# Edit bus route
@app.route('/edit_bus/<int:bus_id>', methods=['GET', 'POST'])
@admin_required
def edit_bus(bus_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        bus_number = request.form['bus_number']
        destination = request.form['destination']
        time = request.form['time']

        try:
            cursor.execute('UPDATE buses SET bus_number = %s, destination = %s, time = %s WHERE id = %s', 
                           (bus_number, destination, time, bus_id))
            conn.commit()
            flash('Bus updated successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        except mysql.connector.Error as err:
            flash('Error: {}'.format(err), 'danger')
    else:
        cursor.execute('SELECT * FROM buses WHERE id = %s', (bus_id,))
        bus = cursor.fetchone()

    cursor.close()
    conn.close()
    return render_template('edit_bus.html', bus=bus)

# Delete bus route
@app.route('/delete_bus/<int:bus_id>', methods=['POST'])
@admin_required
def delete_bus(bus_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute('DELETE FROM buses WHERE id = %s', (bus_id,))
        conn.commit()
        flash('Bus deleted successfully!', 'success')
    except mysql.connector.Error as err:
        flash('Error: {}'.format(err), 'danger')
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('admin_dashboard'))

# Route to manage buses (Edit/Delete)
@app.route('/manage_buses')
@admin_required
def manage_buses():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute('SELECT * FROM buses')
        buses = cursor.fetchall()
    except mysql.connector.Error as err:
        flash('Error fetching buses: {}'.format(err), 'danger')
        buses = []
    finally:
        cursor.close()
        conn.close()

    return render_template('manage_buses.html', buses=buses)

@app.route('/view_reservations_admin')
@admin_required  # Only if it's for admins
def view_reservations_admin():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT reservation_name, bus_id, user_id FROM reservations")
    reservations = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template('view_reservations_admin.html', reservations=reservations)

@app.route('/view_reservations_user')
def view_reservations_user():
    # Ensure the user is logged in before accessing their reservations
    if 'user_id' not in session:
        flash('You need to log in to view your reservations.', 'danger')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(""" 
        SELECT reservations.id, reservations.reservation_name, buses.bus_number, buses.destination, buses.time 
        FROM reservations
        JOIN buses ON reservations.bus_id = buses.id
        WHERE reservations.user_id = %s
    """, (user_id,))
    reservations = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('view_reservations_user.html', reservations=reservations)


   

# Run the Flask app
if __name__ == '__main__':
    app.run(debug=True)
