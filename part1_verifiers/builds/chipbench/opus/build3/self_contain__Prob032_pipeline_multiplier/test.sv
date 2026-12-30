`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    logic [7:0] mul_out_ref;
    logic [7:0] mul_out_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_mul_out = 0, errortime_mul_out = 0;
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

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((mul_out_ref ^ mul_out_dut ^ mul_out_ref) === mul_out_ref)) begin
                if (errors_mul_out == 0) errortime_mul_out = $time;
                errors_mul_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output mul_out: expected %h, got %h", $time, mul_out_ref, mul_out_dut);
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
        rst_n = 0; mul_a = 0; mul_b = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        mul_a = 4'hf; mul_b = 4'hf;
        #(jit()) rst_n = 1;
        for (int i = 0; i < 256; i++) begin @(negedge clk); {mul_a, mul_b} = i[7:0]; end
        for (int i = 0; i < 2000; i++) begin
            @(negedge clk);
            mul_a = $urandom; mul_b = $urandom;
            if (i % 400 == 200) rst_pulse($urandom_range(1, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errors_mul_out, errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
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
