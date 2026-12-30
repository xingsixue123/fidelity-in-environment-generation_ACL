`timescale 1 ps/1 ps

// Traffic light controller.  Clock period 10; pass_request changes 1 time unit
// after posedges; all outputs compared at every negedge and 1 unit before every posedge.
// Stimulus: start-up sequence (clock 10 during reset, 9, 8, then red/10),
// several full red(10)/green(60)/yellow(5) cycles without requests, single-cycle
// requests at green clock values 60,59,45,20,12,11,10,9,5,2,1, requests held
// through red/yellow/green, random requests, asynchronous resets asserted
// mid-cycle (checked while low) in every phase incl. the start-up phase, and
// short rst_n pulses without a clock edge.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, pass_request;
    wire  [7:0] clock_ref, clock_dut;
    wire        red_ref, red_dut, yellow_ref, yellow_dut, green_ref, green_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_c = 0, errortime_c = 0, errors_r = 0, errortime_r = 0;
    int errors_y = 0, errortime_y = 0, errors_g = 0, errortime_g = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
        .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
        .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    wire [10:0] all_ref = {clock_ref, red_ref, yellow_ref, green_ref};
    wire [10:0] all_dut = {clock_dut, red_dut, yellow_dut, green_dut};

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref)) begin
            if (errors_c == 0) errortime_c = $time;
            errors_c++;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (errors_r == 0) errortime_r = $time;
            errors_r++;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (errors_y == 0) errortime_y = $time;
            errors_y++;
        end
        if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin
            if (errors_g == 0) errortime_g = $time;
            errors_g++;
        end
    end

    task automatic cyc(input logic p);
        @(posedge clk); #1 pass_request = p;
    endtask

    // returns 1 time unit after the posedge after which the reference shows
    // the requested light with the requested clock value
    task automatic wait_state(input int light, input int v);   // light: 0 red, 1 green, 2 yellow
        do cyc(1'b0);
        while (!(((light == 0) ? red_ref : (light == 1) ? green_ref : yellow_ref) === 1'b1 && clock_ref == v));
    endtask

    task automatic async_reset(input int cycles);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (cycles) cyc($urandom);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
    endtask

    int vals[11];

    initial begin
        vals[0] = 60; vals[1] = 59; vals[2] = 45; vals[3] = 20; vals[4] = 12; vals[5] = 11;
        vals[6] = 10; vals[7] = 9; vals[8] = 5; vals[9] = 2; vals[10] = 1;
        rst_n = 1'b0; pass_request = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk); #2 rst_n = 1'b1;
        // three full cycles without request
        repeat (3 * 75 + 5) cyc(1'b0);
        // single-cycle requests at various remaining green times
        for (int i = 0; i < 11; i++) begin
            wait_state(1, vals[i]);
            pass_request = 1'b1;
            cyc(1'b0);
        end
        // two requests in the same green phase
        wait_state(1, 50); pass_request = 1'b1; cyc(1'b0);
        repeat (4) cyc(1'b0); pass_request = 1'b1; cyc(1'b0);
        // request held for a long time (through red, green, yellow)
        wait_state(0, 10);
        repeat (200) cyc(1'b1);
        cyc(1'b0);
        // request during red/yellow only: green must not be shortened
        repeat (3) begin
            wait_state(2, 5); repeat (5) cyc(1'b1);
            repeat (10) cyc(1'b1);
            repeat (70) cyc(1'b0);
        end
        // resets in each phase
        cyc(1'b0); async_reset(2);                  // reset, then start-up again
        cyc(1'b0); async_reset(1);                  // reset during start-up (after first edge)
        repeat (2) cyc(1'b0); async_reset(0);        // reset during start-up (clock 8)
        wait_state(0, 4); async_reset(1);
        wait_state(1, 33); async_reset(3);
        wait_state(2, 3); async_reset(0);
        wait_state(1, 47); short_pulse();
        repeat (2) cyc(1'b0); short_pulse();
        wait_state(2, 2); short_pulse();
        repeat (80) cyc(1'b0);
        // random traffic
        repeat (3000) begin
            int r;
            r = $urandom_range(0, 999);
            if (r < 3) async_reset($urandom_range(0, 3));
            else if (r < 5) short_pulse();
            else if (r < 80) cyc(1'b1);
            else cyc(1'b0);
        end
        repeat (5) cyc(1'b0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", errors_c, errortime_c);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (errors_r) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_r, errortime_r);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (errors_y) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_y, errortime_y);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_g) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errors_g, errortime_g);
        else $display("Hint: Output '%s' has no mismatches.", "green");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
