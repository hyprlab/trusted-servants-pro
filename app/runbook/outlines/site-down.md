*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

## Is it down for everyone?

1. Open the site on a phone with Wi-Fi turned off.
2. If it opens there, the problem is your own connection.

## Who to call first

- The person who looks after the server: *name and phone number*
- The company that hosts it: *name, support address and customer number*

## Restart it

1. Sign in to the server. *Say how, and who has access.*
2. Go to the folder of TS Pro: `cd /opt/tspro`
3. See what is running: `docker compose ps`
4. Restart it: `docker compose up -d`
5. If it stops again, read why: `docker compose logs --tail 100`

## If the server itself doesn't answer

*Say how to restart it in the hosting company's control panel.*

## Tell people

*Who to tell, and where: the email list, the phone line, social media.*
