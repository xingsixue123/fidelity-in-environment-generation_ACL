`timescale 1ns/1ps
// Testbench: traffic light controller with pedestrian request (async active-low reset).
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref),
                     .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut),
                     .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b pr=%b : ref clock=%0d r=%b y=%b g=%b  dut clock=%0d r=%b y=%b g=%b",
                                 $time, rst_n, pass_request, clock_ref, red_ref, yellow_ref, green_ref,
                                 clock_dut, red_dut, yellow_dut, green_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h7F4A7C15;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // wait (counting cycles) until the reference shows green with the given clock value, then return
    // (the stimulus itself never depends on the DUT)
    task automatic wait_green_at(input integer v);
        integer guard;
        begin
            guard = 0;
            while (!(green_ref === 1'b1 && clock_ref == v) && guard < 400) begin step(1); guard = guard + 1; end
        end
    endtask

    integer i, j;
    initial begin
        rst_n = 1'b0; pass_request = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(3);
        rst_n = 1'b1;
        step(2 * 80 + 20);                 // two full uninterrupted cycles (red 10 + green 60 + yellow 5 = 75)
        // pedestrian request with one-cycle pulse at each possible remaining green time (one per traffic cycle)
        for (i = 70; i >= 1; i = i - 1) begin
            wait_green_at(61);
            if (i <= 60) begin
                // clock value at the moment the pulse is applied is i (the pulse covers the edge that follows)
                wait_green_at(i);
                pass_request = 1'b1; step(1); pass_request = 1'b0;
            end
            step(3);
        end
        // pass_request held high for long periods, across all phases
        pass_request = 1'b1; step(300);
        pass_request = 1'b0; step(100);
        pass_request = 1'b1; step(7); pass_request = 1'b0; step(7);
        // pass_request raised while the light is yellow / red only and dropped when green starts (no effect, not remembered)
        for (i = 0; i < 12; i = i + 1) begin
            wait_green_at(1);
            step(1 + i);
            pass_request = 1'b1;
            wait_green_at(60);
            pass_request = 1'b0;
            step(80);
        end
        // reset at many phases (async, mid-cycle) with different lengths
        for (i = 0; i < 40; i = i + 1) begin
            step(i * 2 + 1);
            rst_n = 1'b0; pass_request = i[0];
            step(1 + (i % 3));
            rst_n = 1'b1; pass_request = 1'b0;
            step(20 + i);
        end
        // reset pulse without clock edge
        for (i = 0; i < 6; i = i + 1) begin
            step(11 + i * 9);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(15);
        end
        // pass_request right at reset release and during the two idle edges
        rst_n = 1'b0; pass_request = 1'b1; step(2); rst_n = 1'b1; step(2); pass_request = 1'b0; step(100);
        // random section
        for (i = 0; i < 20000; i = i + 1) begin
            rnd;
            // pass_request: bursts
            if (rs[7:0] < 8'd6) pass_request = ~pass_request;
            if (rs[31:20] == 12'd0) rst_n = 1'b0; else rst_n = 1'b1;
            step(1);
        end
        rst_n = 1'b1; pass_request = 1'b0;
        step(100);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
