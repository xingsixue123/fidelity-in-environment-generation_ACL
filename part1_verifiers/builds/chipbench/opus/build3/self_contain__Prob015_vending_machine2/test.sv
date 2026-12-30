`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic d1;
    logic d2;
    logic sel;
    logic out1_ref;
    logic out1_dut;
    logic out2_ref;
    logic out2_dut;
    logic out3_ref;
    logic out3_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_out1 = 0, errortime_out1 = 0;
    int errors_out2 = 0, errortime_out2 = 0;
    int errors_out3 = 0, errortime_out3 = 0;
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
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((out1_ref ^ out1_dut ^ out1_ref) === out1_ref)) begin
                if (errors_out1 == 0) errortime_out1 = $time;
                errors_out1++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output out1: expected %h, got %h", $time, out1_ref, out1_dut);
            end

            if ((1'b1) && !((out2_ref ^ out2_dut ^ out2_ref) === out2_ref)) begin
                if (errors_out2 == 0) errortime_out2 = $time;
                errors_out2++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output out2: expected %h, got %h", $time, out2_ref, out2_dut);
            end

            if ((1'b1) && !((out3_ref ^ out3_dut ^ out3_ref) === out3_ref)) begin
                if (errors_out3 == 0) errortime_out3 = $time;
                errors_out3++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output out3: expected %h, got %h", $time, out3_ref, out3_dut);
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
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst = 1;
        for (int i = 0; i < 4000; i++) begin
            int k;
            @(negedge clk);
            k = $urandom_range(0, 9);
            d1 = (k < 3); d2 = (k >= 2 && k < 5);          // k==2: both high
            if ($urandom_range(0, 15) == 0) sel = ~sel;
            if (i % 600 == 300) rst_pulse($urandom_range(1, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errors_out1, errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errors_out2, errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errors_out3, errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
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
