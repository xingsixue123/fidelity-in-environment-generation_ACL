`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic clk_out7_ref;
    logic clk_out7_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_clk_out7 = 0, errortime_clk_out7 = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    task automatic rst_pulse(input int cycles);
        #(jit()) rst = 1'b0;
        repeat (cycles) @(negedge clk);
        #(jit()) rst = 1'b1;
    endtask

    RefModule good1 (
        .clk_in(clk),
        .rst(rst),
        .clk_out7(clk_out7_ref) );

    TopModule top_module1 (
        .clk_in(clk),
        .rst(rst),
        .clk_out7(clk_out7_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((rst === 1'b1) && !((clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref) === clk_out7_ref)) begin
                if (errors_clk_out7 == 0) errortime_clk_out7 = $time;
                errors_clk_out7++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output clk_out7: expected %h, got %h", $time, clk_out7_ref, clk_out7_dut);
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
        rst = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst = 1;
        repeat (150) @(negedge clk);
        for (int i = 0; i < 8; i++) begin
            rst_pulse($urandom_range(2, 3));
            repeat ($urandom_range(5, 60)) @(negedge clk);
        end
        repeat (100) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errors_clk_out7, errortime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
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
