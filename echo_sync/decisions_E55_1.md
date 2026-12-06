T1-silent-unclosed-socket
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=warm, per-job seconds=4 (task 1 journal read)
acceptance: the 4 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-set-cookie-rides-next-post
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=warm, per-job seconds=2 (task 1 journal read)
acceptance: the 2 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-cache-token-401-slow-question
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=cold, per-job seconds=5 (task 1 journal read)
acceptance: the 5 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-cancel-new-job-connection
decision = fix
measured H7 counters: cancel_new_job=1, new_connection=1 tls=cold, per-job seconds=6 (task 1 journal read)
acceptance: the paid connection is a defect; subtask 2 must stop cancelling the new-job connection.

T1-second-job-cold-tls-socket
decision = fix
measured H7 counters: cancel_new_job=0, new_connection=2 tls=cold, per-job seconds=8 (task 1 journal read)
acceptance: the second job must not open a cold-TLS socket; subtask 2 must reuse the warm socket.
