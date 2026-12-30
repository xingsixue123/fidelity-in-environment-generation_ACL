`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [5:0] second_ref;
    logic [5:0] second_dut;
    logic [5:0] minute_ref;
    logic [5:0] minute_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_second = 0, errortime_second = 0;
    int errors_minute = 0, errortime_minute = 0;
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

    // once minute has reached 60 the stopwatch is paused: second must not count any more
    // (the exact paused value of second is not specified; 1 (just wrapped) or 0 are accepted)
    always @(negedge clk) if (check_en && rst_n === 1'b1 && minute_ref == 6'd60) begin
        if (!(second_dut === 6'd0 || second_dut === 6'd1)) aux_fail($sformatf("second = %0d while paused", second_dut));
    end

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((minute_ref != 6'd60) && !((second_ref ^ second_dut ^ second_ref) === second_ref)) begin
                if (errors_second == 0) errortime_second = $time;
                errors_second++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output second: expected %h, got %h", $time, second_ref, second_dut);
            end

            if ((1'b1) && !((minute_ref ^ minute_dut ^ minute_ref) === minute_ref)) begin
                if (errors_minute == 0) errortime_minute = $time;
                errors_minute++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output minute: expected %h, got %h", $time, minute_ref, minute_dut);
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
        rst_n = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        repeat (200) @(negedge clk);
        rst_pulse(2);
        repeat (3750) @(negedge clk);    // reaches minute 60 and stays paused
        rst_pulse(1);
        repeat (130) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errors_second, errortime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errors_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errors_minute, errortime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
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
