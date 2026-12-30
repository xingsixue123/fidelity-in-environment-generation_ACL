`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// All outputs are compared 1 ps before every clock edge (both edges).
// pass_request is driven from the reference's current light/countdown so that it hits
// specific remaining green times (60, 30, 12, 11, 10, 2, 1 ...), plus random and held patterns.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       pass_request;
    wire  [7:0] clock_ref, clock_dut;
    wire        red_ref, red_dut, yellow_ref, yellow_dut, green_ref, green_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                           .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_clock = 0, errt_clock = 0;
    int err_red = 0, errt_red = 0;
    int err_yellow = 0, errt_yellow = 0;
    int err_green = 0, errt_green = 0;

    task automatic check();
        samples++;
        if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (clock_ref !== clock_dut) begin
            if (err_clock == 0) errt_clock = $time;
            err_clock++;
        end
        if (red_ref !== red_dut) begin
            if (err_red == 0) errt_red = $time;
            err_red++;
        end
        if (yellow_ref !== yellow_dut) begin
            if (err_yellow == 0) errt_yellow = $time;
            err_yellow++;
        end
        if (green_ref !== green_dut) begin
            if (err_green == 0) errt_green = $time;
            err_green++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 33033;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    task automatic step(input logic p);
        @(negedge clk);
        pass_request = p;
    endtask

    task automatic idle(input int n);
        repeat (n) step(1'b0);
    endtask

    // wait (pass_request=0) until the reference is green with the given countdown, then request for 1 cycle
    task automatic request_at(input int v);
        int guard;
        guard = 0;
        @(negedge clk);
        while (!(green_ref === 1'b1 && clock_ref == v) && guard < 200) begin
            pass_request = 1'b0;
            @(negedge clk);
            guard++;
        end
        pass_request = 1'b1;
        @(negedge clk);
        pass_request = 1'b0;
    endtask

    task automatic run_random(input int n, input int pct);
        repeat (n) step(rnd(0, 99) < pct);
    endtask

    task automatic wait_light(input int which, input int v);   // 0 red, 1 green, 2 yellow
        int guard;
        guard = 0;
        @(negedge clk);
        pass_request = 1'b0;
        while (!(((which == 0) ? red_ref : (which == 1) ? green_ref : yellow_ref) === 1'b1 && clock_ref == v) && guard < 200) begin
            @(negedge clk);
            pass_request = 1'b0;
            guard++;
        end
    endtask

    initial begin
        rst_n = 1'b1; pass_request = 1'b0;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        idle(160);                             // two full red/green/yellow rounds without requests
        // single-cycle requests at specific remaining green times
        request_at(60); request_at(59); request_at(30); request_at(13); request_at(12);
        request_at(11); request_at(10); request_at(9); request_at(2); request_at(1);
        // two requests in the same green phase
        request_at(50); idle(3); step(1'b1); step(1'b0);
        request_at(40); idle(15);
        // request held high for a long time (also through red/yellow)
        repeat (200) step(1'b1);
        // requests only outside green
        repeat (160) step(green_ref !== 1'b1);
        run_random(300, 5);
        run_random(150, 40);
        // asynchronous reset in the middle of green, asserted between clock edges
        wait_light(1, 33);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        run_random(120, 10);
        // short reset pulse (no clock edge) during yellow
        wait_light(2, 3);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        idle(1);
        // short reset pulse during the post-reset start-up (clock 9)
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        idle(90);
        // reset during red, held over several edges with requests active, released at a negedge
        wait_light(0, 6);
        @(posedge clk); #2 rst_n = 1'b0;
        step(1'b1); step(1'b1); step(1'b1);
        rst_n = 1'b1;
        repeat (20) step(1'b1);
        run_random(200, 8);
        #1 $finish;
    end

    final begin
        if (err_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", err_clock, errt_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", err_green, errt_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
