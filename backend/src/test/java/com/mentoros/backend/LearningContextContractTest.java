package com.mentoros.backend;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.ArgumentMatchers.eq;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mentoros.backend.ai.AiClient;
import com.mentoros.backend.auth.AuthService;
import com.mentoros.backend.common.ApiException;
import com.mentoros.backend.learning.LearningModels.*;
import com.mentoros.backend.learning.LearningService;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import java.util.List;
import java.util.HexFormat;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest @ActiveProfiles("test")
class LearningContextContractTest {
    @MockitoBean AiClient ai;
    @Autowired LearningService learning;
    @Autowired AuthService auth;
    @Autowired ObjectMapper json;
    @MockitoSpyBean JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactions;

    @Test void optimisticVersionCannotBeTruncatedFromFractionalJson() {
        assertThrows(com.fasterxml.jackson.core.JsonProcessingException.class,()->json.readValue(
                "{\"submissionId\":\"40000000-0000-0000-0000-000000000001\",\"expectedVersion\":1.9,\"message\":\"Explain fractions\"}",
                SendMessage.class));
    }

    @Test void exportedSyntheticContextsMatchPythonAndFailureDoesNotCommit() throws Exception {
        var user=auth.register("context-"+UUID.randomUUID()+"@example.test","SyntheticContextPassword42!").user();
        UUID topic=UUID.fromString("20000000-0000-0000-0000-000000000001");
        var session=learning.create(user.id(),new CreateSession(topic,"Context contract"));
        Path output=Path.of("target/context-contract"); Files.createDirectories(output);
        doAnswer(invocation -> {
            Files.writeString(output.resolve("conversation.json"),json.writeValueAsString(invocation.getArgument(0)));
            throw new ApiException(503,"ai_unavailable");
        }).when(ai).adapt(any());
        assertThrows(ApiException.class,()->learning.message(user.id(),session.id(),
                new SendMessage(UUID.randomUUID(),0L,"Explain fractions",null)));
        assertEquals(0,learning.session(user.id(),session.id()).version());
        assertTrue(learning.messages(user.id(),session.id(),0,20).items().isEmpty());
        UUID exercise=UUID.fromString("30000000-0000-0000-0000-000000000001");
        var assigned=learning.assign(user.id(),session.id(),new Assign(exercise,0L));
        doAnswer(invocation -> {
            Files.writeString(output.resolve("answer.json"),json.writeValueAsString(invocation.getArgument(0)));
            throw new ApiException(503,"ai_unavailable");
        }).when(ai).adapt(any());
        assertThrows(ApiException.class,()->learning.answer(user.id(),exercise,new Answer(session.id(),
                assigned.activeAssignment().id(),UUID.randomUUID(),assigned.version(),"2/5")));
        assertEquals(assigned.version(),learning.session(user.id(),session.id()).version());
        assertTrue(learning.messages(user.id(),session.id(),0,20).items().isEmpty());
    }

    @Test void prerequisiteEvidenceRevisionChangingDuringAiRejectsStaleTurn() {
        var user=auth.register("revision-"+UUID.randomUUID()+"@example.test","SyntheticRevisionPassword42!").user();
        var session=learning.create(user.id(),new CreateSession(
                UUID.fromString("20000000-0000-0000-0000-000000000001"),"Revision guard"));
        doAnswer(invocation -> {
            // Simulates another committed assessment while the remote call is in flight.
            jdbc.update("INSERT INTO student_mastery(student_id,topic_id,score,attempts_count,last_attempt_at,version) "
                    + "VALUES (?,?::uuid,0.500,1,now(),1)",user.id(),"20000000-0000-0000-0000-000000000002");
            jdbc.update("UPDATE student_learning_revision SET version=version+1 WHERE student_id=?",user.id());
            return json.createObjectNode(); // Stale check must precede any proposal consumption.
        }).when(ai).adapt(any());
        ApiException failure=assertThrows(ApiException.class,()->learning.message(user.id(),session.id(),
                new SendMessage(UUID.randomUUID(),0L,"Explain fractions",null)));
        assertEquals("stale_learning_context",failure.code());
        assertTrue(learning.messages(user.id(),session.id(),0,20).items().isEmpty());
        assertEquals(0,learning.session(user.id(),session.id()).version());
    }

    @Test void identicalCommitBetweenReplayLookupAndPreparationStillReplays() throws Exception {
        var user=auth.register("replay-"+UUID.randomUUID()+"@example.test","SyntheticReplayPassword42!").user();
        var session=learning.create(user.id(),new CreateSession(
                UUID.fromString("20000000-0000-0000-0000-000000000001"),"Replay race"));
        var message=new SendMessage(UUID.randomUUID(),0L,"Explain fractions",null);
        var committed=new TurnResult(message.submissionId(),session.id(),1L,List.of(),null,null,null,"committed");
        String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(
                ("message"+session.id()+json.writeValueAsString(message)).getBytes(StandardCharsets.UTF_8)));
        AtomicBoolean injected=new AtomicBoolean();
        String query="SELECT s.*,t.code FROM teaching_session s JOIN topic t ON t.id=s.topic_id WHERE s.id=? AND s.student_id=?";
        doAnswer(invocation -> {
            if(injected.compareAndSet(false,true)) {
                TransactionTemplate concurrentCommit=new TransactionTemplate(transactions);
                concurrentCommit.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
                String response=json.writeValueAsString(committed);
                concurrentCommit.executeWithoutResult(status -> {
                    jdbc.update("UPDATE teaching_session SET version=1 WHERE id=?",session.id());
                    jdbc.update("INSERT INTO turn_submission(student_id,submission_id,session_id,payload_hash,response) "
                            + "VALUES (?,?,?,?,CAST(? AS jsonb))",user.id(),message.submissionId(),session.id(),hash,response);
                });
            }
            return invocation.callRealMethod();
        }).when(jdbc).query(eq(query),org.mockito.ArgumentMatchers.<RowMapper<SessionView>>any(),
                eq(session.id()),eq(user.id()));
        assertEquals(committed,learning.message(user.id(),session.id(),message));
        assertTrue(injected.get());
    }
}
