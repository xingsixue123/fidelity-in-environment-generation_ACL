`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    logic [3:0] S_ref;
    logic [3:0] S_dut;
    logic CO_ref;
    logic CO_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_S = 0, errortime_S = 0;
    int errors_CO = 0, errortime_CO = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref) );

    TopModule top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((S_ref ^ S_dut ^ S_ref) === S_ref)) begin
                if (errors_S == 0) errortime_S = $time;
                errors_S++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output S: expected %h, got %h", $time, S_ref, S_dut);
            end

            if ((1'b1) && !((CO_ref ^ CO_dut ^ CO_ref) === CO_ref)) begin
                if (errors_CO == 0) errortime_CO = $time;
                errors_CO++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output CO: expected %h, got %h", $time, CO_ref, CO_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    // a passed transaction level check counts as one sample
    task automatic aux_pass();
        samples++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        @(negedge clk); check_en = 1'b1;
        repeat (2) for (int i = 0; i < 512; i++) begin {C_1, A_in, B_in} = i[8:0]; @(negedge clk); end
        repeat (500) begin {C_1, A_in, B_in} = $urandom; @(negedge clk); end
        $finish;
    end

    final begin
        if (errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errors_S, errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", errors_CO, errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
