package com.mentoros.backend.learning;

import static com.mentoros.backend.learning.LearningModels.*;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.mentoros.backend.ai.AiClient;
import com.mentoros.backend.catalog.CatalogService;
import com.mentoros.backend.common.ApiException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class LearningService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    private final CatalogService catalog;
    private final AiClient ai;
    private final TransactionTemplate writes;
    private final TransactionTemplate reads;
    public LearningService(JdbcTemplate jdbc, ObjectMapper json, CatalogService catalog,
            AiClient ai, PlatformTransactionManager manager) {
        this.jdbc=jdbc; this.json=json; this.catalog=catalog; this.ai=ai;
        writes=new TransactionTemplate(manager);
        reads=new TransactionTemplate(manager);
        reads.setReadOnly(true);
        reads.setIsolationLevel(TransactionDefinition.ISOLATION_REPEATABLE_READ);
    }
    private record Mastery(BigDecimal score, int count, Instant last, long version) {}
    private record Prepared(SessionView session, Mastery mastery, ObjectNode request,
            UUID assignmentId, UUID exerciseId, UUID attemptId, Instant attemptedAt, long learningRevision) {}
    private String encode(Object object) {
        try { return json.writeValueAsString(object); }
        catch (JsonProcessingException e) { throw new IllegalStateException("Serialization failed"); }
    }
    private JsonNode tree(String text) {
        try { return json.readTree(text); }
        catch (JsonProcessingException e) { throw new IllegalStateException("Stored data invalid"); }
    }
    private <T> T decode(JsonNode node, Class<T> type) {
        try { return json.treeToValue(node,type); }
        catch (JsonProcessingException e) { throw new IllegalStateException("Stored data invalid"); }
    }
    public SessionView create(UUID student, CreateSession request) {
        var topic=catalog.topic(request.topicId());
        UUID id=UUID.randomUUID();
        return writes.execute(status -> {
            jdbc.update("INSERT INTO student_learning_revision(student_id) VALUES (?) ON CONFLICT DO NOTHING",student);
            jdbc.update("INSERT INTO student_mastery(student_id,topic_id) VALUES (?,?) ON CONFLICT DO NOTHING",
                    student,topic.id());
            jdbc.update("INSERT INTO teaching_session(id,student_id,topic_id,title) VALUES (?,?,?,?)",
                    id,student,topic.id(),request.title()==null || request.title().isBlank()?topic.name():request.title());
            return session(student,id);
        });
    }
    public SessionView session(UUID student, UUID id) { return loadSession(student,id,false); }
    private SessionView loadSession(UUID student, UUID id, boolean lock) {
        var list=jdbc.query("SELECT s.*,t.code FROM teaching_session s JOIN topic t ON t.id=s.topic_id "
                + "WHERE s.id=? AND s.student_id=?"+(lock?" FOR UPDATE OF s":""),
                (row,index)->mapSession(row),id,student);
        if(list.isEmpty()) throw new ApiException(404,"session_not_found");
        return list.getFirst();
    }
    private SessionView mapSession(ResultSet row) throws SQLException {
        UUID id=row.getObject("id",UUID.class);
        var assignment=jdbc.query("SELECT a.*,e.question,e.difficulty,e.safe_hints FROM exercise_assignment a "
                + "JOIN exercise e ON e.id=a.exercise_id WHERE a.session_id=? AND a.active",
                (a,i)->new AssignmentView(a.getObject("id",UUID.class),a.getObject("exercise_id",UUID.class),
                        a.getString("question"),a.getInt("difficulty"),
                        !tree(a.getString("safe_hints")).isEmpty(),a.getInt("hints_used")),id);
        return new SessionView(id,row.getLong("sequence"),row.getObject("topic_id",UUID.class),row.getString("code"),
                row.getString("title"),row.getString("status"),row.getLong("version"),
                row.getTimestamp("created_at").toInstant(),row.getTimestamp("updated_at").toInstant(),
                assignment.isEmpty()?null:assignment.getFirst());
    }
    public Page<SessionView> sessions(UUID student,long after,int limit) {
        var rows=jdbc.query("SELECT s.*,t.code FROM teaching_session s JOIN topic t ON t.id=s.topic_id "
                + "WHERE s.student_id=? AND s.sequence>? ORDER BY s.sequence LIMIT ?",
                (row,index)->mapSession(row),student,after,limit+1);
        boolean more=rows.size()>limit;
        var items=List.copyOf(rows.subList(0,Math.min(rows.size(),limit)));
        return new Page<>(items,more?items.getLast().cursor():null);
    }
    private void active(SessionView session,long expected) {
        if(!session.status().equals("active")) throw new ApiException(409,"session_closed");
        if(session.version()!=expected) throw new ApiException(409,"stale_version");
    }
    public SessionView assign(UUID student,UUID id,Assign request) {
        var exercise=catalog.exercise(request.exerciseId());
        return writes.execute(status -> {
            var s=loadSession(student,id,true); active(s,request.expectedVersion());
            if(!s.topicId().equals(exercise.topicId())) throw new ApiException(422,"exercise_topic_mismatch");
            if(s.activeAssignment()!=null) throw new ApiException(409,"assignment_active");
            jdbc.update("INSERT INTO exercise_assignment(id,session_id,exercise_id) VALUES (?,?,?)",
                    UUID.randomUUID(),id,exercise.id());
            bump(id); return session(student,id);
        });
    }
    public SessionView close(UUID student,UUID id,Close request) {
        return writes.execute(status -> {
            var s=loadSession(student,id,true); active(s,request.expectedVersion());
            jdbc.update("UPDATE teaching_session SET status='closed' WHERE id=?",id);
            jdbc.update("UPDATE exercise_assignment SET active=false WHERE session_id=?",id);
            bump(id); return session(student,id);
        });
    }
    private void bump(UUID id) {
        jdbc.update("UPDATE teaching_session SET version=version+1,updated_at=now() WHERE id=?",id);
    }
    public Page<MessageView> messages(UUID student,UUID id,long after,int limit) {
        session(student,id);
        var rows=jdbc.query("SELECT * FROM conversation_message WHERE session_id=? AND sequence>? ORDER BY sequence LIMIT ?",
                (row,index)->mapMessage(row),id,after,limit+1);
        boolean more=rows.size()>limit;
        var items=List.copyOf(rows.subList(0,Math.min(rows.size(),limit)));
        return new Page<>(items,more?items.getLast().sequence():null);
    }
    private MessageView mapMessage(ResultSet row) throws SQLException {
        String metadata=row.getString("source_metadata");
        return new MessageView(row.getObject("id",UUID.class),row.getLong("sequence"),row.getString("role"),
                row.getString("content"),metadata==null?null:decode(tree(metadata),TeachingView.class),
                row.getTimestamp("created_at").toInstant());
    }
    private Mastery mastery(UUID student,UUID topic,boolean lock) {
        return jdbc.queryForObject("SELECT * FROM student_mastery WHERE student_id=? AND topic_id=?"+(lock?" FOR UPDATE":""),
                (row,index)->new Mastery(row.getBigDecimal("score"),row.getInt("attempts_count"),
                        row.getTimestamp("last_attempt_at")==null?null:row.getTimestamp("last_attempt_at").toInstant(),
                        row.getLong("version")),student,topic);
    }
    private TurnResult replay(UUID student,UUID submission,UUID session,String hash) {
        var found=jdbc.query("SELECT session_id,payload_hash,response FROM turn_submission WHERE student_id=? AND submission_id=?",
                (row,index)->{
                    if(!row.getObject("session_id",UUID.class).equals(session) || !row.getString("payload_hash").equals(hash))
                        throw new ApiException(409,"submission_conflict");
                    return decode(tree(row.getString("response")),TurnResult.class);
                },student,submission);
        return found.isEmpty()?null:found.getFirst();
    }
    private String hash(String type,UUID path,Object request) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest((type+path+encode(request)).getBytes(StandardCharsets.UTF_8))); }
        catch(NoSuchAlgorithmException e) { throw new IllegalStateException("Digest unavailable"); }
    }
    public TurnResult message(UUID student,UUID id,SendMessage request) {
        return turn(student,id,request.submissionId(),request.expectedVersion(),request.message(),
                request.requestedAction()==null?null:request.requestedAction().name(),null,null,hash("message",id,request));
    }
    public TurnResult answer(UUID student,UUID exerciseId,Answer request) {
        return turn(student,request.sessionId(),request.submissionId(),request.expectedVersion(),request.answer(),
                null,exerciseId,request.assignmentId(),hash("answer",exerciseId,request));
    }
    private TurnResult turn(UUID student,UUID id,UUID submission,long expected,String message,String action,
            UUID exerciseId,UUID assignmentId,String hash) {
        TurnResult prior=replay(student,submission,id,hash);
        if(prior!=null) return prior;
        Prepared prepared;
        try {
            prepared=reads.execute(status->prepare(student,id,submission,expected,message,action,exerciseId,assignmentId));
        } catch(ApiException preparationFailure) {
            // A matching submission may commit between the first replay lookup and snapshot loading.
            // Recheck outside the completed read transaction before returning a stale/closed conflict.
            if(preparationFailure.status()==409) {
                TurnResult committed=replay(student,submission,id,hash);
                if(committed!=null) return committed;
            }
            throw preparationFailure;
        }
        JsonNode result=ai.adapt(prepared.request()); // No database transaction or row lock during remote work.
        try { return writes.execute(status -> {
            long revision=jdbc.queryForObject("SELECT version FROM student_learning_revision WHERE student_id=? FOR UPDATE",Long.class,student);
            Mastery current=mastery(student,prepared.session().topicId(),true);
            SessionView session=loadSession(student,id,true);
            TurnResult repeated=replay(student,submission,id,hash);
            if(repeated!=null) return repeated;
            active(session,expected);
            if(revision!=prepared.learningRevision() || current.version()!=prepared.mastery().version())
                throw new ApiException(409,"stale_learning_context");
            List<MessageView> messages=new ArrayList<>();
            messages.add(insertMessage(id,"student",message,null));
            AssessmentResult assessment=null; MasteryView progress=null;
            if(exerciseId==null) {
                JsonNode teaching=result.path("teaching_response");
                TeachingView source=new TeachingView(teaching.path("kind").asText(),teaching.path("generation_status").asText(),
                        teaching.path("model").asText(),teaching.path("prompt_version").asText(),teaching.path("fallback_code").asText());
                messages.add(insertMessage(id,"assistant",teaching.path("text").asText(),source));
                if("hint".equals(source.kind()) && !"unavailable".equals(source.generationStatus()) && session.activeAssignment()!=null)
                    jdbc.update("UPDATE exercise_assignment SET hints_used=LEAST(hints_used+1,1000000) WHERE id=?",session.activeAssignment().id());
            } else {
                if(session.activeAssignment()==null || !session.activeAssignment().id().equals(assignmentId))
                    throw new ApiException(409,"assignment_changed");
                JsonNode evaluation=result.path("assessment");
                String outcome=evaluation.path("public_result").path("result").asText();
                String reason=evaluation.path("public_result").path("reason").asText();
                jdbc.update("INSERT INTO assessment_attempt(id,student_id,session_id,exercise_id,assignment_id,submission_id,answer,result,reason,attempted_at) "
                        + "VALUES (?,?,?,?,?,?,?,?,?,?)",prepared.attemptId(),student,id,exerciseId,assignmentId,submission,message,outcome,reason,
                        Timestamp.from(prepared.attemptedAt()));
                JsonNode proposal=result.path("mastery_proposal");
                BigDecimal score=new BigDecimal(proposal.path("calculation").path("new_score").asText());
                int count=proposal.path("attempts_count_after").asInt();
                Instant last=proposal.path("last_attempt_at_after").isNull()?null:Instant.parse(proposal.path("last_attempt_at_after").asText());
                jdbc.update("UPDATE student_mastery SET score=?,attempts_count=?,last_attempt_at=?,version=version+1 WHERE student_id=? AND topic_id=?",
                        score,count,last==null?null:Timestamp.from(last),student,session.topicId());
                jdbc.update("UPDATE student_learning_revision SET version=version+1 WHERE student_id=?",student);
                jdbc.update("INSERT INTO mastery_audit VALUES (?,?,?,?,CAST(? AS jsonb),?)",prepared.attemptId(),current.score(),score,
                        "heuristic-v1",encode(proposal.path("calculation")),prepared.request().path("snapshot_version").asText());
                for(JsonNode evidence:result.path("misconception_analysis").path("candidate_observations")) {
                    jdbc.update("INSERT INTO misconception_observation VALUES (?,?,?,?,?,?,CAST(? AS jsonb)) ON CONFLICT DO NOTHING",
                            student,session.topicId(),exerciseId,prepared.attemptId(),evidence.path("code").asText(),
                            Timestamp.from(prepared.attemptedAt()),encode(evidence));
                }
                for(JsonNode event:result.path("event_proposals")) {
                    jdbc.update("INSERT INTO learning_event(id,student_id,session_id,attempt_id,idempotency_key,event_type,payload) "
                            + "VALUES (?,?,?,?,?,?,CAST(? AS jsonb)) ON CONFLICT DO NOTHING",UUID.randomUUID(),student,id,prepared.attemptId(),
                            event.path("idempotency_key").asText(),event.path("event_type").asText(),encode(event));
                }
                jdbc.update("UPDATE exercise_assignment SET active=false WHERE id=?",assignmentId);
                assessment=new AssessmentResult(prepared.attemptId(),assignmentId,submission,outcome,reason,"restricted-sympy-v1");
                progress=new MasteryView(score.toPlainString(),count,"heuristic-v1");
                String feedback=switch(outcome) { case "correct"->"Your answer was verified as correct.";
                    case "incorrect"->"Your answer was verified as incorrect. Review the approach before another exercise.";
                    default->"Your answer could not be verified. Try an exact expression in a new assignment."; };
                messages.add(insertMessage(id,"assistant",feedback,null));
            }
            bump(id);
            JsonNode next=result.path("next_action");
            TurnResult response=new TurnResult(submission,id,expected+1,List.copyOf(messages),assessment,progress,
                    new NextActionView(next.path("action").asText(),next.path("reason").asText(),next.path("basis").asText(),
                            next.path("assignment_status").asText()),"committed");
            jdbc.update("INSERT INTO turn_submission(student_id,submission_id,session_id,payload_hash,response) VALUES (?,?,?,?,CAST(? AS jsonb))",
                    student,submission,id,hash,encode(response));
            return response;
        }); } catch(DuplicateKeyException duplicate) {
            TurnResult committed=replay(student,submission,id,hash);
            if(committed!=null) return committed;
            throw new ApiException(409,"submission_conflict");
        }
    }
    private Prepared prepare(UUID student,UUID id,UUID submission,long expected,String message,String action,
            UUID exerciseId,UUID assignmentId) {
        SessionView session=session(student,id); active(session,expected);
        var topic=catalog.topic(session.topicId());
        Mastery mastery=mastery(student,topic.id(),false);
        long revision=jdbc.queryForObject("SELECT version FROM student_learning_revision WHERE student_id=?",Long.class,student);
        String snapshot="s"+session.version()+"m"+mastery.version()+"r"+revision;
        ObjectNode request=json.createObjectNode();
        request.put("contract_version","1").put("student_id",student.toString()).put("session_id",id.toString())
                .put("subject_code",topic.subjectCode()).put("request_id",submission.toString()).put("snapshot_version",snapshot)
                .put("student_message",message).put("intent",exerciseId==null?"question":"answer").put("topic_code",topic.code())
                .put("generate_teaching",exerciseId==null);
        if(action!=null) request.put("requested_action",action);
        ObjectNode context=request.putObject("context");
        context.put("student_id",student.toString()).put("session_id",id.toString()).put("subject_code",topic.subjectCode())
                .put("snapshot_version",snapshot).put("topic_id",topic.id().toString()).put("topic_code",topic.code());
        ObjectNode evidence=context.putObject("mastery");
        evidence.put("score",mastery.score()).put("attempts_count",mastery.count());
        if(mastery.last()==null) evidence.putNull("last_attempt_at"); else evidence.put("last_attempt_at",mastery.last().toString());
        ArrayNode recent=context.putArray("recent_messages");
        var history=jdbc.query("SELECT role,content FROM conversation_message WHERE session_id=? ORDER BY sequence DESC LIMIT 6",
                (row,index)->new String[]{row.getString("role"),row.getString("content")},id);
        Collections.reverse(history);
        for(String[] item:history) recent.addObject().put("role",item[0]).put("content",item[1].substring(0,Math.min(1000,item[1].length())));
        ArrayNode groups=context.putArray("misconceptions");
        var observations=jdbc.query("SELECT code,evidence FROM misconception_observation WHERE student_id=? AND topic_id=? ORDER BY observed_at,exercise_id LIMIT 100",
                (row,index)->new String[]{row.getString("code"),row.getString("evidence")},student,topic.id());
        Map<String,ArrayNode> grouped=new LinkedHashMap<>();
        for(String[] item:observations) {
            ArrayNode list=grouped.get(item[0]);
            if(list==null) { var group=groups.addObject().put("code",item[0]); list=group.putArray("observations"); grouped.put(item[0],list); }
            list.add(tree(item[1]));
        }
        // Only verified prerequisite evidence is supplied; absence never invents a deficit.
        ArrayNode prerequisites=context.putArray("prerequisites");
        if(topic.code().equals("fractions")) {
            var prior=jdbc.query("SELECT m.* FROM student_mastery m JOIN topic t ON t.id=m.topic_id WHERE m.student_id=? AND t.code='arithmetic' AND m.attempts_count>0",
                    (row,index)->new Mastery(row.getBigDecimal("score"),row.getInt("attempts_count"),
                            row.getTimestamp("last_attempt_at").toInstant(),row.getLong("version")),student);
            if(!prior.isEmpty()) {
                var p=prerequisites.addObject().put("topic_code","arithmetic").putObject("mastery");
                p.put("score",prior.getFirst().score()).put("attempts_count",prior.getFirst().count())
                        .put("last_attempt_at",prior.getFirst().last().toString());
            }
        }
        UUID attempt=UUID.randomUUID(); Instant now=Instant.now().truncatedTo(ChronoUnit.MICROS);
        if(session.activeAssignment()!=null) {
            var assigned=session.activeAssignment(); var exercise=catalog.exercise(assigned.exerciseId());
            request.put("active_exercise_id",exercise.id().toString());
            context.put("active_exercise_id",exercise.id().toString());
            context.putObject("active_exercise").put("exercise_id",exercise.id().toString()).put("assignment_id",assigned.id().toString())
                    .put("topic_id",topic.id().toString()).put("topic_code",topic.code()).put("question_text",exercise.question())
                    .put("difficulty",exercise.difficulty()).set("safe_hints",json.valueToTree(exercise.safeHints()));
        }
        if(exerciseId!=null) {
            var assigned=session.activeAssignment();
            if(assigned==null || !assigned.id().equals(assignmentId) || !assigned.exerciseId().equals(exerciseId))
                throw new ApiException(409,"assignment_mismatch");
            var exercise=catalog.exercise(exerciseId);
            ObjectNode input=request.putObject("assessment_input");
            for(String key:List.of("student_id","session_id","subject_code","contract_version","request_id","snapshot_version","topic_code")) input.set(key,request.get(key));
            input.put("topic_id",topic.id().toString()).put("exercise_id",exerciseId.toString()).put("assignment_id",assignmentId.toString())
                    .put("attempt_id",attempt.toString()).put("submission_id",submission.toString()).put("answer",message)
                    .put("reference_expression",exercise.referenceExpression());
            input.putObject("rules").put("answer_variable","x").set("error_patterns",exercise.errorPatterns());
            request.putObject("answer_learning").put("attempted_at",now.toString()).put("hints_used",assigned.hintsUsed());
        }
        return new Prepared(session,mastery,request,assignmentId,exerciseId,attempt,now,revision);
    }
    private MessageView insertMessage(UUID session,String role,String content,TeachingView teaching) {
        UUID id=UUID.randomUUID();
        return jdbc.queryForObject("INSERT INTO conversation_message(id,session_id,role,content,source_metadata) VALUES (?,?,?,?,CAST(? AS jsonb)) RETURNING *",
                (row,index)->mapMessage(row),id,session,role,content,teaching==null?null:encode(teaching));
    }
}
