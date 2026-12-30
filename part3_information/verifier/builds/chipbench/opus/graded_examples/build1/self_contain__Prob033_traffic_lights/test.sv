`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    input  [7:0] clock_ref,
    input        green_ref,
    input        yellow_ref,
    output logic rst_n,
    output logic pass_request
);
    int longp;

    // Wait (driving pass_request=0) until the reference shows green with the given
    // remaining time, then assert pass_request (changed at negedge) so that it is
    // seen by exactly 'len' rising edges, the first one while clock == remaining.
    task tb_req_at(input int remaining, input int len);
        @(negedge clk) pass_request <= 1'b0;
        while (!(green_ref && clock_ref == remaining)) @(negedge clk);
        pass_request <= 1'b1;
        repeat (len) @(negedge clk);
        pass_request <= 1'b0;
    endtask

    initial begin
        // Reset asserted at time 0, released mid-cycle
        rst_n <= 1'b0; pass_request <= 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;

        // Two full red/green/yellow cycles without request
        repeat (160) @(posedge clk);

        // Requests at various remaining green times (single-cycle pulses)
        tb_req_at(60, 1);
        tb_req_at(30, 1);
        tb_req_at(11, 1);
        tb_req_at(10, 1);
        tb_req_at(9, 1);
        tb_req_at(1, 1);
        tb_req_at(59, 1);
        tb_req_at(12, 1);
        // Held requests
        tb_req_at(45, 20);
        tb_req_at(20, 3);
        // Request held across a complete cycle (red, green, yellow)
        @(posedge clk) pass_request <= 1'b1;
        repeat (200) @(posedge clk);
        @(posedge clk) pass_request <= 1'b0;
        // Requests during red and yellow only (no effect)
        repeat (100) @(posedge clk) pass_request <= !green_ref;
        @(posedge clk) pass_request <= 1'b0;
        repeat (80) @(posedge clk);

        // Asynchronous reset during green, between clock edges
        @(negedge clk) while (!(green_ref && clock_ref == 40)) @(negedge clk);
        @(posedge clk);
        #2 rst_n <= 1'b0;
        @(posedge clk);
        #3 rst_n <= 1'b1;
        // Asynchronous reset during the start-up phase (lights off, clock 9)
        @(posedge clk);
        #2 rst_n <= 1'b0;
        @(posedge clk) pass_request <= 1'b1;
        #3 rst_n <= 1'b1;
        repeat (3) @(posedge clk);
        @(posedge clk) pass_request <= 1'b0;
        repeat (40) @(posedge clk);
        // Short pulse (covering no rising edge) during yellow
        @(negedge clk) while (!(yellow_ref && clock_ref == 3)) @(negedge clk);
        @(posedge clk);
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        repeat (30) @(posedge clk);
        // Reset spanning a rising edge, released at negedge, with request active
        @(posedge clk) pass_request <= 1'b1;
        @(negedge clk) rst_n <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;
        repeat (100) @(posedge clk);
        @(posedge clk) pass_request <= 1'b0;

        // Random section: sparse requests and bursts, occasional asynchronous resets
        repeat (4000) @(posedge clk) begin
            pass_request <= ($urandom % 40 == 0) || (pass_request && ($urandom % 4 != 0));
            if ($urandom % 400 == 0) begin
                longp = $urandom & 1;
                #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end
        @(posedge clk) pass_request <= 1'b0;
        repeat (100) @(posedge clk);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_clock;
        int errortime_clock;
        int errors_red;
        int errortime_red;
        int errors_yellow;
        int errortime_yellow;
        int errors_green;
        int errortime_green;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       pass_request;
    logic [7:0] clock_ref, clock_dut;
    logic       red_ref, red_dut;
    logic       yellow_ref, yellow_dut;
    logic       green_ref, green_dut;

    stimulus_gen stim1 (.clk, .clock_ref, .green_ref, .yellow_ref, .rst_n, .pass_request);
    RefModule good1 (.clk, .rst_n, .pass_request, .clock(clock_ref), .red(red_ref),
                     .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk, .rst_n, .pass_request, .clock(clock_dut), .red(red_dut),
                           .yellow(yellow_dut), .green(green_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { clock_ref, red_ref, yellow_ref, green_ref } ===
                      ( { clock_ref, red_ref, yellow_ref, green_ref } ^
                        { clock_dut, red_dut, yellow_dut, green_dut } ^
                        { clock_ref, red_ref, yellow_ref, green_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref)) begin
            if (stats1.errors_clock == 0) stats1.errortime_clock = $time;
            stats1.errors_clock++;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (stats1.errors_red == 0) stats1.errortime_red = $time;
            stats1.errors_red++;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (stats1.errors_yellow == 0) stats1.errortime_yellow = $time;
            stats1.errors_yellow++;
        end
        if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin
            if (stats1.errors_green == 0) stats1.errortime_green = $time;
            stats1.errors_green++;
        end
        #1;
    end

    final begin
        if (stats1.errors_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", stats1.errors_clock, stats1.errortime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (stats1.errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", stats1.errors_red, stats1.errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (stats1.errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", stats1.errors_yellow, stats1.errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (stats1.errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", stats1.errors_green, stats1.errortime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
