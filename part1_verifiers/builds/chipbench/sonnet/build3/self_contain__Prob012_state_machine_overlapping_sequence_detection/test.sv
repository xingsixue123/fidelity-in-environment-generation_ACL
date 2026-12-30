`timescale 1ns/1ps
// Testbench: overlapping "1011" sequence detector (Moore FSM + registered flag).
// The prompt only says "reset is active low" (sync or async not specified): comparison is masked from the
// moment reset is asserted until the first clock edge afterwards. Reset is always held across >= 1 clock edge.
module tb;
    reg  clk = 0;
    always #5 clk = ~clk;      // posedge at 5, 15, 25, ...

    reg  rst, data;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     mask    = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if (flag_ref !== flag_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b data=%b exp flag=%b got %b", $time, rst, data, flag_ref, flag_dut);
                end
            end
        end
    end

    // ---------------- stimulus helpers (all called at posedge+2) ----------------
    task step(input d);          // present d for the next rising edge, then move to the following posedge+2
        begin
            data = d;
            @(posedge clk); #2;
        end
    endtask

    task step_late(input d);     // data is wrong until after the falling edge, correct at the rising edge
        begin
            data = ~d;
            #5;
            data = d;
            @(posedge clk); #2;
        end
    endtask

    task bits(input [31:0] v, input integer n);   // send n bits of v, MSB first
        integer j;
        begin
            for (j = n - 1; j >= 0; j = j - 1) step(v[j]);
        end
    endtask

    task do_reset(input integer n);   // assert reset across n rising edges (n>=1); masks compare until first edge passed
        begin
            rst = 0; mask = 1;
            data = $urandom;
            repeat (n) begin @(posedge clk); #2; data = $urandom; end
            // the edge has passed; outputs have settled (reset state)
            mask = 0;
            rst = 1;
        end
    endtask

    integer i, k, dens;
    reg [31:0] lf;
    initial begin
        rst = 1; data = 0;
        #1;
        // initial reset (outputs are X before this)
        rst = 0; mask = 1;
        repeat (3) begin @(posedge clk); #2; end
        rst = 1; mask = 0; chk = 1;
        data = 0;
        @(posedge clk); #2;

        // ---- directed ----
        bits(32'b1011, 4);             // single match
        bits(32'b0000, 4);
        bits(32'b10110111, 8);         // overlapping: two matches
        bits(32'b0000, 3);
        bits(32'b1011011, 7);          // 1011 011 -> second match shares the last 1 (matches at bits 3 and 6)
        bits(32'b0000, 3);
        bits(32'b101011, 6);
        bits(32'b1011011011, 10);
        bits(32'b0000, 3);
        bits(32'b11011, 5);            // no match
        bits(32'b1010, 4);
        bits(32'b1001, 4);
        bits(32'b0101, 4);
        bits(32'b1111, 4);
        bits(32'b1101, 4);
        bits(32'b10101011, 8);
        bits(32'b101101011, 9);
        bits(32'b1011_1011, 8);
        bits(32'b1011_1_1011, 9);
        bits(32'b0000, 4);

        // ---- reset in the middle of a pattern: pattern split by reset must not match ----
        bits(32'b101, 3);
        do_reset(1);
        bits(32'b1, 1);                // would have been 1011 without reset
        bits(32'b0000, 3);
        bits(32'b10, 2);
        do_reset(2);
        bits(32'b11, 2);
        bits(32'b0000, 3);
        // reset in the accept state (state==S1011 and flag pending)
        bits(32'b1011, 4);
        do_reset(1);                   // flag would have risen in the next cycle: must be cleared
        bits(32'b0000, 4);
        // reset one cycle later (flag==1 at the time reset asserts)
        bits(32'b1011, 4);
        step(0);
        do_reset(1);
        bits(32'b0000, 4);
        // after reset the first bits count fully (1011 right after reset release)
        do_reset(3);
        bits(32'b1011, 4);
        bits(32'b0, 3);
        // reset released and immediately data
        do_reset(1);
        bits(32'b10110, 5);
        bits(32'b11, 2);
        bits(32'b0, 3);

        // ---- random streams of different densities, including randomly timed resets ----
        lf = 32'hACE1_2468;
        for (k = 0; k < 8; k = k + 1) begin
            dens = (k % 4);                    // 0:50% 1:75% ones 2:25% ones 3:pattern-rich
            for (i = 0; i < 700; i = i + 1) begin
                lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
                case (dens)
                    0: step(lf[7]);
                    1: step(lf[7] | lf[11]);
                    2: step(lf[7] & lf[11]);
                    3: begin
                        // emit random fragments of 1011 / 10 / 1
                        case (lf[10:8] % 4)
                            0: bits(32'b1011, 4);
                            1: bits(32'b10, 2);
                            2: bits(32'b1, 1);
                            3: bits(32'b0, 1);
                        endcase
                    end
                endcase
                if (lf[20:13] == 8'd3) do_reset(1 + lf[3:2] % 2);   // ~0.4% chance per step
            end
            // extra half-cycle-late data changes (a data line that is only correct at the rising edge)
            for (i = 0; i < 150; i = i + 1) begin
                lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
                step_late(lf[7] | (lf[12] & lf[13]));
            end
        end
        bits(32'b0, 4);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
