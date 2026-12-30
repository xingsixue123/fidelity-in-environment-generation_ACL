`timescale 1ns/1ps
// Testbench: traffic light controller (async active-low reset, pedestrian request shortens green to 10).
// The stimulus is generated from the REFERENCE outputs only (so it is identical for any DUT):
//  * pass_request is applied as single-cycle pulses at every possible clock value of the green phase (2..60) and at
//    every clock value in red/yellow (no effect expected), as a level held from some clock value on, and randomly.
//  * pass_request is never asserted in the very last green cycle (green on, clock == 1): the prompt does not
//    define the interplay with the reload to yellow at that single instant.
//  * async resets at all phases of the cycle (start-up, around the cnt==3/2/1 instants, red/green/yellow), mid-cycle
//    assertion, long resets, short resets without a clock edge.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, yellow_ref, green_ref;
    wire       red_dut, yellow_dut, green_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref),
                     .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut),
                     .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b pr=%b exp clock=%0d rYG=%b%b%b got clock=%0d rYG=%b%b%b",
                                 $time, rst_n, pass_request, clock_ref, red_ref, yellow_ref, green_ref,
                                 clock_dut, red_dut, yellow_dut, green_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            @(posedge clk);
            #off;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
        end
    endtask

    reg        hold;
    reg  [7:0] thresh;
    reg [31:0] lfsr;

    wire risky = (green_ref === 1'b1) && (clock_ref <= 8'd1);

    // one clock cycle with the request value decided from (hold | dir | random) and masked in the risky instant
    task step(input dir);
        begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            pass_request = (hold | dir | (lfsr[15:8] < thresh)) & ~risky;
            cyc(1);
        end
    endtask

    task idle(input integer n);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) step(1'b0);
        end
    endtask

    integer v, i, k, safety;

    // wait (idle cycles) until the reference shows <light> with the given clock value
    task wait_red(input integer c);
        begin safety = 0; while (!((red_ref === 1'b1) && (clock_ref == c)) && safety < 400) begin step(1'b0); safety = safety + 1; end end
    endtask
    task wait_green(input integer c);
        begin safety = 0; while (!((green_ref === 1'b1) && (clock_ref == c)) && safety < 400) begin step(1'b0); safety = safety + 1; end end
    endtask
    task wait_yellow(input integer c);
        begin safety = 0; while (!((yellow_ref === 1'b1) && (clock_ref == c)) && safety < 400) begin step(1'b0); safety = safety + 1; end end
    endtask

    initial begin
        rst_n = 1'b0; pass_request = 1'b0; hold = 1'b0; thresh = 8'd0;
        lfsr = 32'h0033_7AF1;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        // 1) free running, no requests: start-up sequence and four full cycles
        idle(4 * 75 + 20);

        // 2) directed single-cycle requests: every green clock value 2..60, plus a red and a yellow value per period
        for (v = 2; v <= 60; v = v + 1) begin
            wait_red((v % 10) + 1);   step(1'b1);
            wait_green(v);            step(1'b1);
            wait_yellow((v % 5) + 1); step(1'b1);
            idle(3);
        end
        idle(80);

        // 3) request held (level) from a given green clock value on, through the end of the period
        for (i = 0; i < 14; i = i + 1) begin
            case (i)
                0: v = 60; 1: v = 59; 2: v = 45; 3: v = 30; 4: v = 20; 5: v = 13; 6: v = 12; 7: v = 11;
                8: v = 10; 9: v = 9; 10: v = 5; 11: v = 3; 12: v = 2; default: v = 40;
            endcase
            wait_green(v);
            hold = 1'b1;
            wait_yellow(3);
            hold = 1'b0;
            idle(4);
        end
        // request held through the whole red + green + yellow (also across several periods)
        wait_red(10); hold = 1'b1; idle(2 * 75 + 11); hold = 1'b0; idle(80);
        // two separate requests in the same green phase
        for (v = 14; v <= 50; v = v + 9) begin
            wait_green(60); idle(2); step(1'b1); idle(v % 7); step(1'b1); step(1'b1); idle(100);
        end

        // 4) resets at selected phases (async, asserted mid-cycle, held over >= 1 clock edge)
        for (i = 0; i < 12; i = i + 1) begin
            // selected phase targets
            case (i % 12)
                0: wait_red(10);    1: wait_red(3);     2: wait_red(2);     3: wait_red(1);
                4: wait_green(60);  5: wait_green(11);  6: wait_green(3);   7: wait_green(1);
                8: wait_yellow(5);  9: wait_yellow(3);  10: wait_yellow(2); default: wait_yellow(1);
            endcase
            rst_pulse(1 + (i % 8), 12 + 3 * i);
            idle(1 + (i % 3));
            idle(100);
        end
        // reset during start-up (lights off phase), at each of the first edges; and just after release
        for (i = 0; i < 6; i = i + 1) begin
            rst_pulse(2 + i, 15);
            idle(i);
            rst_pulse(1 + i, 12);
            idle(95);
        end
        // short reset pulses without clock edge, at many instants (across the whole period)
        for (i = 0; i < 40; i = i + 1) begin
            idle(1 + (i * 7) % 29);
            rst_pulse(1 + (i % 3), 2 + (i % 2));
            idle(1 + (i % 4));
        end
        idle(100);
        // long reset
        rst_pulse(3, 301); idle(100);
        // pass_request asserted during reset and just after release
        for (i = 0; i < 5; i = i + 1) begin
            idle(20 + i * 11);
            pass_request = 1'b1;
            rst_pulse(2 + i, 25 + i);
            pass_request = 1'b1;
            cyc(1);
            pass_request = 1'b0;
            idle(100);
        end

        // 5) random request densities, resets sprinkled in
        for (i = 0; i < 9; i = i + 1) begin
            case (i)
                0: thresh = 8'd2;  1: thresh = 8'd6;  2: thresh = 8'd20; 3: thresh = 8'd60;  4: thresh = 8'd128;
                5: thresh = 8'd250; 6: thresh = 8'd1; 7: thresh = 8'd10; default: thresh = 8'd40;
            endcase
            for (k = 0; k < 1500; k = k + 1) begin
                step(1'b0);
                if (i >= 3 && lfsr[27:20] == 8'h5A) rst_pulse(1 + (lfsr[30:28] % 8), 1 + (lfsr[19:16] % 9) + (lfsr[31] ? 10 : 0));
            end
        end
        thresh = 8'd0;
        idle(200);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #500000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
