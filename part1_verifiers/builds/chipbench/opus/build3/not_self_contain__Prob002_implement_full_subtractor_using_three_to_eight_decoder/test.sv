`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic A;
    logic B;
    logic Ci;
    logic D_ref;
    logic D_dut;
    logic Co_ref;
    logic Co_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_D = 0, errortime_D = 0;
    int errors_Co = 0, errortime_Co = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((D_ref ^ D_dut ^ D_ref) === D_ref)) begin
                if (errors_D == 0) errortime_D = $time;
                errors_D++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output D: expected %h, got %h", $time, D_ref, D_dut);
            end

            if ((1'b1) && !((Co_ref ^ Co_dut ^ Co_ref) === Co_ref)) begin
                if (errors_Co == 0) errortime_Co = $time;
                errors_Co++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output Co: expected %h, got %h", $time, Co_ref, Co_dut);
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

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        A = 0; B = 0; Ci = 0;
        @(negedge clk); check_en = 1'b1;
        repeat (4)
            for (int i = 0; i < 8; i++) begin {A, B, Ci} = i[2:0]; @(negedge clk); end
        repeat (200) begin {A, B, Ci} = $urandom; @(negedge clk); end
        $finish;
    end

    final begin
        if (errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errors_D, errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", errors_Co, errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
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
