`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic pass_request;
    logic [7:0] clock_ref;
    logic [7:0] clock_dut;
    logic red_ref;
    logic red_dut;
    logic yellow_ref;
    logic yellow_dut;
    logic green_ref;
    logic green_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_clock = 0, errortime_clock = 0;
    int errors_red = 0, errortime_red = 0;
    int errors_yellow = 0, errortime_yellow = 0;
    int errors_green = 0, errortime_green = 0;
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
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((clock_ref ^ clock_dut ^ clock_ref) === clock_ref)) begin
                if (errors_clock == 0) errortime_clock = $time;
                errors_clock++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output clock: expected %h, got %h", $time, clock_ref, clock_dut);
            end

            if ((1'b1) && !((red_ref ^ red_dut ^ red_ref) === red_ref)) begin
                if (errors_red == 0) errortime_red = $time;
                errors_red++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output red: expected %h, got %h", $time, red_ref, red_dut);
            end

            if ((1'b1) && !((yellow_ref ^ yellow_dut ^ yellow_ref) === yellow_ref)) begin
                if (errors_yellow == 0) errortime_yellow = $time;
                errors_yellow++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output yellow: expected %h, got %h", $time, yellow_ref, yellow_dut);
            end

            if ((1'b1) && !((green_ref ^ green_dut ^ green_ref) === green_ref)) begin
                if (errors_green == 0) errortime_green = $time;
                errors_green++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output green: expected %h, got %h", $time, green_ref, green_dut);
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
        rst_n = 0; pass_request = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        repeat (240) @(negedge clk);              // three undisturbed cycles
        for (int i = 0; i < 2600; i++) begin
            @(negedge clk);
            case ((i / 400) % 3)
                0: pass_request = ($urandom_range(0, 39) == 0);
                1: pass_request = ($urandom_range(0, 3) == 0);
                default: pass_request = ($urandom_range(0, 199) == 0);
            endcase
            if (i % 900 == 450) rst_pulse($urandom_range(1, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", errors_clock, errortime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errors_green, errortime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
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
