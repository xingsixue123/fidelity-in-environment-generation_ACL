`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic data;
    logic match_ref;
    logic match_dut;
    logic not_match_ref;
    logic not_match_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_match = 0, errortime_match = 0;
    int errors_not_match = 0, errortime_not_match = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    localparam [5:0] PAT = 6'b011100;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((match_ref ^ match_dut ^ match_ref) === match_ref)) begin
                if (errors_match == 0) errortime_match = $time;
                errors_match++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output match: expected %h, got %h", $time, match_ref, match_dut);
            end

            if ((1'b1) && !((not_match_ref ^ not_match_dut ^ not_match_ref) === not_match_ref)) begin
                if (errors_not_match == 0) errortime_not_match = $time;
                errors_not_match++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output not_match: expected %h, got %h", $time, not_match_ref, not_match_dut);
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
        rst_n = 0; data = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        for (int seg = 0; seg < 8; seg++) begin
            // release so that the next rising edge samples the first bit of the first group
            @(negedge clk);
            data = 1'b0;
            #($urandom_range(1, 3)) rst_n = 1;
            for (int g = 0; g < 50; g++) begin
                logic [5:0] p;
                int k;
                k = $urandom_range(0, 9);
                if (k < 4) p = PAT;
                else if (k < 7) p = PAT ^ (6'b1 << $urandom_range(0, 5));
                else p = $urandom;
                for (int b = 5; b >= 0; b--) begin
                    if (!(g == 0 && b == 5)) @(negedge clk);
                    data = p[b];
                end
                // occasionally reset in the middle of a group
                if (seg < 7 && g == 49) begin
                    repeat ($urandom_range(0, 4)) begin @(negedge clk); data = $urandom; end
                    #(jit()) rst_n = 0;
                    repeat ($urandom_range(1, 2)) @(negedge clk);
                end
            end
        end
        repeat (4) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", errors_not_match, errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
