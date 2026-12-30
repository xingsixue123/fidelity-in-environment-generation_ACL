`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic mode;
    logic [3:0] number_ref;
    logic [3:0] number_dut;
    logic zero_ref;
    logic zero_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_number = 0, errortime_number = 0;
    int errors_zero = 0, errortime_zero = 0;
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
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((number_ref ^ number_dut ^ number_ref) === number_ref)) begin
                if (errors_number == 0) errortime_number = $time;
                errors_number++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output number: expected %h, got %h", $time, number_ref, number_dut);
            end

            if ((1'b1) && !((zero_ref ^ zero_dut ^ zero_ref) === zero_ref)) begin
                if (errors_zero == 0) errortime_zero = $time;
                errors_zero++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output zero: expected %h, got %h", $time, zero_ref, zero_dut);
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
        rst_n = 0; mode = 1;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        repeat (25) @(negedge clk);
        mode = 0;
        repeat (25) @(negedge clk);
        for (int i = 0; i < 300; i++) begin
            mode = $urandom;
            repeat ($urandom_range(1, 14)) @(negedge clk);
            if (i % 60 == 30) begin rst_pulse($urandom_range(1, 3)); @(negedge clk); end
        end
        $finish;
    end

    final begin
        if (errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_number, errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
