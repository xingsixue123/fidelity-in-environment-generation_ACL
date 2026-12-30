`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    logic [7:0] d_ref;
    logic [7:0] d_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_d = 0, errortime_d = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((d_ref ^ d_dut ^ d_ref) === d_ref)) begin
                if (errors_d == 0) errortime_d = $time;
                errors_d++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output d: expected %h, got %h", $time, d_ref, d_dut);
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
        rst_n = 0; a = 0; b = 0; c = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #2 rst_n = 1;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            a = $urandom; b = $urandom; c = $urandom;
            case ($urandom_range(0, 7))
                0: b = a;
                1: c = a;
                2: c = b;
                3: begin a = 8'hff; b = 8'hff; c = $urandom; end
                4: begin a = $urandom_range(0, 3); b = $urandom_range(0, 3); c = $urandom_range(0, 3); end
                default: ;
            endcase
            // asynchronous reset pulses at arbitrary points of the cycle
            if ((i % 500) == 250 || $urandom_range(0, 299) == 0) begin
                #(jit()) rst_n = 0;
                repeat ($urandom_range(1, 3)) @(negedge clk);
                #(jit()) rst_n = 1;
            end
        end
        @(negedge clk);
        $finish;
    end

    final begin
        if (errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errors_d, errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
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
