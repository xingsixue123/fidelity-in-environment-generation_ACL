`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic a;
    logic match_ref;
    logic match_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_match = 0, errortime_match = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    task automatic rst_pulse(input int cycles);
        #(jit()) rst_n = 1'b0;
        repeat (cycles) @(negedge clk);
        #(jit()) rst_n = 1'b1;
    endtask

    localparam [7:0] PAT = 8'b0111_0001;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((rst_n === 1'b1) && !((match_ref ^ match_dut ^ match_ref) === match_ref)) begin
                if (errors_match == 0) errortime_match = $time;
                errors_match++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output match: expected %h, got %h", $time, match_ref, match_dut);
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
        rst_n = 0; a = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        for (int i = 0; i < 400; i++) begin
            int k;
            k = $urandom_range(0, 9);
            if (k < 4) begin
                // the pattern, possibly followed by more of it
                for (int b = 7; b >= 0; b--) begin @(negedge clk); a = PAT[b]; end
            end else if (k < 6) begin
                // near miss: pattern with one bit flipped
                int f = $urandom_range(0, 7);
                for (int b = 7; b >= 0; b--) begin @(negedge clk); a = PAT[b] ^ (b == f); end
            end else begin
                repeat ($urandom_range(1, 10)) begin @(negedge clk); a = $urandom; end
            end
            if (i % 100 == 50) begin @(negedge clk); rst_pulse($urandom_range(2, 3)); end
        end
        repeat (4) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
