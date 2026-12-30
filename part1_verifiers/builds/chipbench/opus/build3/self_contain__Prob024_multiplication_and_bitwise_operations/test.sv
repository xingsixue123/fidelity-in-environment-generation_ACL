`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [7:0] A;
    logic [15:0] B_ref;
    logic [15:0] B_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_B = 0, errortime_B = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .A(A),
        .B(B_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((B_ref ^ B_dut ^ B_ref) === B_ref)) begin
                if (errors_B == 0) errortime_B = $time;
                errors_B++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output B: expected %h, got %h", $time, B_ref, B_dut);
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
        A = 0;
        @(negedge clk); check_en = 1'b1;
        for (int i = 0; i < 256; i++) begin A = i[7:0]; @(negedge clk); end
        repeat (300) begin A = $urandom; @(negedge clk); end
        $finish;
    end

    final begin
        if (errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errors_B, errortime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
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
