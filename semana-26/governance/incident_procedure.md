# Incident procedure for LegacyBridge

**Status: draft, not signed.** **Owner:** the operator. It covers the AWS deployment, not the port to Google Cloud.

> Not legal advice. Counsel decides whether a law asks to tell an authority or the people affected, and by when.

> **This procedure has never been run on the deployed system.** The steps come from its code and from AWS's documentation. Try the switch once before the first
> use.

## What counts as an incident

| Level | Examples | First step |
|---|---|---|
| **Serious** | Personal data reached somebody who should not see it; an order was approved by nobody, or by somebody else's account; a forbidden use | **Switch it off,** then tell the system owner and the privacy lead |
| **Medium** | A wrong figure led to a decision; a planted text changed an answer; an alarm of cost that does not go back to normal | Tell the system owner the same day. They decide whether to switch it off |
| **Minor** | An answer in the wrong language, a question with no answer | Write it down for the monthly review |

When in doubt, switch it off. The questions can wait: people still have today's reports.

## 1. Switch it off

A limit of 0 [stops a Lambda function from processing any events](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html) until the limit
is removed. Four functions have to stop: the one that takes questions and shows answers, the one that thinks, the one that runs the tools, and the one that
approves.

```bash
for name in FuncionConsultas FuncionAgente FuncionHerramientas FuncionAprobar; do
  id=$(aws cloudformation list-stack-resources --stack-name semana19-computo --region us-east-1 --output text \
    --query "StackResourceSummaries[?ResourceType=='AWS::Lambda::Function' && starts_with(LogicalResourceId, '$name')].PhysicalResourceId" | tr -d '[:space:]')
  if [ -z "$id" ]; then echo "NOT FOUND, stop it by hand: $name"; continue; fi
  aws lambda put-function-concurrency --region us-east-1 --function-name "$id" --reserved-concurrent-executions 0
  echo "$name: $(aws lambda get-function-concurrency --region us-east-1 --function-name "$id" --output text)"
done
```

It needs an administrator, or a role with `cloudformation:ListStackResources` on the stack, and `lambda:PutFunctionConcurrency` and
`lambda:GetFunctionConcurrency` on those functions. **Each of the four lines has to end in 0.**

**What happens then:**
- **A new question** gets an error at once.
- **The answers already given** can no longer be read, not even by the person who asked. That matters when an answer holds personal data.
- **A question already running** can take up to 2 minutes to end. It cannot start a new use of the tools.
- **An order or a decision already in progress** can still be written. Look at the orders again after five minutes.
- **An order that waits for approval** cannot be approved while the system is off. Its request expires after 24 hours (section 4).
- **Nothing is deleted.** Do not use the teardown script for this: it deletes the evidence.

**Check that it is off:** send a question, and open an earlier answer. Both have to fail.

## 2. Keep the evidence

The answers and the application logs are deleted after 7 days, and the network logs after 1 day. **The text of the question is not kept.** On the first day, the
operator saves:
- the question, asked to the person who wrote it, and the time;
- who noticed the problem, and what they saw;
- the answers and logs of those hours, in a folder that only the people of this procedure can open;
- the orders registered or approved since the problem started, and their requests in the history of the approval workflow.

## 3. Tell the people who need to know

| Who | When | Who tells them |
|---|---|---|
| System owner and privacy lead | At once if it is serious; the same day if it is medium | Operator |
| Users | The same day, with what they should not trust and since when | System owner |
| The people affected | As soon as we know who they are, and counsel agrees on how | Privacy lead |
| Counsel | The same day, whenever personal data or a forbidden use is involved. Some deadlines are short: the GDPR gives 72 hours to notify many personal data breaches | Privacy lead |
| The builder | The same day | Operator |

## 4. Fix it, and switch it on again

1. The builder finds the cause and adds a test that fails because of it.
2. The fix passes that test and the usual ones.
3. After the fix is deployed, the operator checks that the four limits are still 0, and sets them again if they are not: a deployment can put the usual ones
   back. Nothing else is deployed while the system is off.
4. The operator looks for orders that are still pending:
   - **Less than 24 hours old:** they can be approved again as soon as the system is on, so the approver reviews them first.
   - **Older:** the system can no longer approve or reject them, and each one blocks new orders for its product. A database administrator closes them.
5. **The system owner decides in writing** to switch it on. The builder does not decide alone.
6. The operator puts back the usual limits, with the same command. Removing the limits instead would leave the functions with none:

| Function | Usual limit |
|---|---|
| `FuncionConsultas` | 5 |
| `FuncionAgente` | 4 |
| `FuncionHerramientas` | 2 |
| `FuncionAprobar` | 2 |

## 5. Learn from it

Within two weeks, one page: what happened, who it affected, why no control stopped it, and what changes. If the harm was not in the
[impact assessment](../results/impact_assessment.md), add it.

## Contacts

| Role | Name | Phone |
|---|---|---|
| System owner | | |
| Privacy lead | | |
| Operator on call | | |
| Counsel | | |
