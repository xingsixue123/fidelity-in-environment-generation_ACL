`timescale 1 ps/1 ps
`default_nettype wire

// clk: rising edges at 5, 15, 25, ..., falling edges at 10, 20, ...; samples 1 unit before every edge
// (t = 4 mod 5). pass_request and rst_n only change at t = 1..3 mod 5 (never on an edge / sample).
module tb_stim (
    input              clk,
    input        [7:0] c_ref,      // reference outputs, used only to steer directed stimulus
    input              r_ref, y_ref, g_ref,
    output logic       rst_n,
    output logic       pass_request
);
    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    task automatic rst_pulse(input int pre, input int len);
        #(pre); wait_safe(); rst_n = 1'b0;
        #(len); wait_safe(); rst_n = 1'b1;
    endtask

    // wait (checking at falling edges) until green is on and clock == v
    task automatic wait_green_val(input logic [7:0] v);
        int k;
        k = 0;
        @(negedge clk);
        while (!(g_ref === 1'b1 && c_ref === v) && k < 1000) begin @(negedge clk); k++; end
    endtask

    // wait until light (0 red, 1 yellow, 2 green) is on with clock == v
    task automatic wait_light_val(input int l, input logic [7:0] v);
        int k;
        k = 0;
        @(negedge clk);
        while (!(((l == 0) ? r_ref : (l == 1) ? y_ref : g_ref) === 1'b1 && c_ref === v) && k < 1000) begin
            @(negedge clk); k++;
        end
    endtask

    // pass_request high for n rising edges, starting with the next rising edge
    task automatic pass_for(input int n);
        #($urandom_range(1, 3)) pass_request = 1'b1;
        repeat (n) @(posedge clk);
        #($urandom_range(1, 3)) pass_request = 1'b0;
    endtask

    int i, v, n, k;
    initial begin
        rst_n = 1'b1;                    // outputs undefined before the first reset
        pass_request = 1'b0;
        #2  rst_n = 1'b0;
        #20 rst_n = 1'b1;                // t = 22, between edges
        repeat (160) @(posedge clk);     // >2 normal cycles: red 10, green 60, yellow 5

        // one-cycle request at every remaining green time 60..1
        for (v = 60; v >= 1; v--) begin
            wait_green_val(v);
            pass_for(1);
        end
        // two- / three-cycle requests
        for (v = 58; v >= 8; v -= 5) begin
            wait_green_val(v);
            pass_for(2 + (v % 2));
        end
        // request around the threshold (11, 10, 9) and repeated requests after shortening
        for (k = 0; k < 3; k++) begin
            wait_green_val(12 - k);
            pass_for(1);
            wait_green_val(7);
            pass_for(4);
        end
        wait_green_val(40); pass_for(1);
        wait_green_val(8);  pass_for(1);      // second request after shortening: no effect

        // request held high for a long time (every green is 60 then 10..1)
        #2 pass_request = 1'b1;
        repeat (300) @(posedge clk);
        #2 pass_request = 1'b0;

        // request rising during red / yellow at different points and held into green
        for (v = 10; v >= 1; v -= 3) begin
            wait_light_val(0, v);
            pass_for(10 - v + 3);
        end
        for (v = 5; v >= 1; v--) begin
            wait_light_val(1, v);
            pass_for(5 + 10 + v);
        end
        // requests only during red / yellow (no effect)
        for (v = 10; v >= 1; v--) begin
            wait_light_val(0, v);
            pass_for(1);
        end
        for (v = 5; v >= 1; v--) begin
            wait_light_val(1, v);
            pass_for(1);
        end
        wait_light_val(0, 10); pass_for(10);  // whole red phase
        wait_light_val(1, 5);  pass_for(5);   // whole yellow phase
        // request during the start-up phase after reset
        rst_pulse(2, 13);
        pass_for(5);
        repeat (100) @(posedge clk);

        // asynchronous resets at different points
        wait_light_val(0, 6);  rst_pulse(1, 3);   // during red
        repeat (1) @(posedge clk); rst_pulse(2, 2); // during start-up (after first edge)
        repeat (2) @(posedge clk); rst_pulse(3, 1); // during start-up (after second edge)
        repeat (3) @(posedge clk); rst_pulse(1, 6); // right after red turned on
        wait_light_val(0, 1);  rst_pulse(2, 2);   // last red cycle
        wait_green_val(60);    rst_pulse(1, 33);  // first green cycle, held over several edges
        wait_green_val(30);    pass_for(1); wait_green_val(5); rst_pulse(3, 4);
        wait_green_val(1);     rst_pulse(2, 1);   // last green cycle
        wait_light_val(1, 3);  rst_pulse(1, 2);   // during yellow
        wait_light_val(1, 1);  rst_pulse(2, 3);   // last yellow cycle
        wait_green_val(45);
        #1 pass_request = 1'b1;
        rst_pulse(1, 25);                         // reset with request active
        repeat (90) @(posedge clk);
        #2 pass_request = 1'b0;
        repeat (80) @(posedge clk);

        // random request patterns
        for (i = 0; i < 4000; i++) begin
            @(posedge clk);
            #($urandom_range(1, 3));
            case ((i / 500) % 4)
                0: pass_request = ($urandom_range(0, 40) == 0);
                1: pass_request = ($urandom_range(0, 3) == 0);
                2: pass_request = ($urandom_range(0, 1) == 0);
                default: pass_request = ($urandom_range(0, 150) == 0);
            endcase
            if ($urandom_range(0, 400) == 0) rst_pulse($urandom_range(0, 4), $urandom_range(1, 30));
        end
        #2 pass_request = 1'b0;
        repeat (200) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_clock = 0, errortime_clock = 0;
    int errors_red = 0, errortime_red = 0;
    int errors_yellow = 0, errortime_yellow = 0;
    int errors_green = 0, errortime_green = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n, pass_request;
    logic [7:0] clock_ref, clock_dut;
    logic       red_ref, red_dut, yellow_ref, yellow_dut, green_ref, green_dut;

    tb_stim stim1 (.clk(clk), .c_ref(clock_ref), .r_ref(red_ref), .y_ref(yellow_ref), .g_ref(green_ref),
                   .rst_n(rst_n), .pass_request(pass_request));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    wire tb_match = ({clock_ref, red_ref, yellow_ref, green_ref} ===
                     ({clock_ref, red_ref, yellow_ref, green_ref} ^ {clock_dut, red_dut, yellow_dut, green_dut} ^
                      {clock_ref, red_ref, yellow_ref, green_ref}));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (!tb_match) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref)) begin
                if (errors_clock == 0) errortime_clock = $time;
                errors_clock++;
            end
            if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
                if (errors_red == 0) errortime_red = $time;
                errors_red++;
            end
            if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
                if (errors_yellow == 0) errortime_yellow = $time;
                errors_yellow++;
            end
            if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin
                if (errors_green == 0) errortime_green = $time;
                errors_green++;
            end
            #5;
        end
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
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
