`timescale 1ns/1ps

// Testbench skeleton:
//  * clk rising edges at 5, 15, 25 ... ns (period 10 ns).
//  * stimulus is applied 1 ns after a rising edge (asynchronous resets also at other offsets).
//  * outputs are compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (right after the edge,
//    after the stimulus change, after the falling edge, just before the next rising edge).
//    A reference bit that is X matches anything; otherwise the DUT bit must be identical (===).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg a;
    wire match_ref;
    wire match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    integer errors = 0, samples = 0;
    integer err_match = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        if (^r !== 1'bx) bad_bits = (r !== d);      // fast path: reference has no X/Z bit
        else
            for (int i = 0; i < w; i++)
                if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(match_ref, match_dut, 1)) begin e = 1'b1; err_match++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // reset was asserted at 2 ns (asynchronously): the reset values must be visible before the first clock edge
    initial begin #4.5; check(); end

    // ---------------- helpers ----------------
    reg [31:0] rs = 32'h1BADC0DE;
    function automatic [31:0] rnd(input int unused);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // asynchronous reset pulse: start d ns after the current time, hold h ns, then re-synchronise to clk+1
    task automatic rst_pulse(input real d, input real h);
        begin
            #(d); rst_n = 1'b0;
            #(h); rst_n = 1'b1;
            @(posedge clk); #1;
        end
    endtask

    integer k;
    reg [31:0] r;
    reg [8:0]  pat;
    task automatic sendb(input [63:0] v, input int n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) begin
                a = v[i];
                cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        a = 1'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        sendb(64'd0, 12);
        // reset between two edges (released before the next edge), then immediately the last 8 pattern bits:
        // the cleared MSB of the shift register is part of the match, so the register must be cleared by the reset
        #2 rst_n = 1'b0; #3 rst_n = 1'b1;
        sendb(8'b11011110, 8);  sendb(64'd0, 5);
        sendb(64'hFF, 10);
        #2 rst_n = 1'b0; #3 rst_n = 1'b1;
        sendb(8'b11000110, 8);  sendb(64'd0, 5);
        // all eight middle values
        for (k = 0; k < 8; k = k + 1) begin
            sendb({3'b011, k[2:0], 3'b110}, 9);
            sendb(64'd0, 4);
        end
        for (k = 0; k < 8; k = k + 1) begin
            sendb({3'b011, k[2:0], 3'b110}, 9);
            sendb(64'hFFF, 5);
        end
        // overlapped patterns (the last 0 of the first is the first 0 of the second)
        sendb(9'b011000110, 9);  sendb(8'b11000110, 8);  sendb(64'd0, 4);
        sendb(9'b011111110, 9);  sendb(8'b11111110, 8);  sendb(8'b11011110, 8); sendb(64'd0, 4);
        // single-bit flips of the six fixed bits (no match), also front half only / back half only
        for (k = 0; k < 9; k = k + 1) begin
            pat = {3'b011, 3'b101, 3'b110} ^ (9'd1 << k);
            sendb(pat, 9);
            sendb(64'd0, 3);
            sendb(64'hFF, 3);
        end
        sendb(9'b011101011, 9);  sendb(64'd0, 3);
        sendb(9'b001101110, 9);  sendb(64'd0, 3);
        sendb(9'b011011110, 9);  sendb(64'd0, 3);
        // asynchronous reset: when match is high; right after the last bit; with the front half already registered
        sendb(9'b011010110, 9); a = 1'b0; cyc(1);
        rst_pulse(2.0, 3.0);
        sendb(64'd0, 4);
        sendb(9'b011010110, 9); a = 1'b0;
        rst_pulse(2.0, 3.0);
        sendb(64'd0, 4);
        sendb(9'b011010110, 9); a = 1'b0; cyc(1);
        rst_pulse(2.0, 16.0);
        sendb(64'd0, 4);
        // reset in the middle of a pattern
        sendb(5'b01101, 5); a = 1'b0;
        rst_pulse(2.0, 3.0);
        sendb(4'b0110, 4);  sendb(64'd0, 4);
        // random section
        for (k = 0; k < 1500; k = k + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1:    sendb(rnd(0), 1 + rnd(0) % 12);
                2, 3, 4: sendb({3'b011, rnd(0), 3'b110}, 9);
                5, 6:    begin pat = {3'b011, rnd(0), 3'b110} ^ (9'd1 << (rnd(0) % 9)); sendb(pat, 9); end
                7:       begin sendb({3'b011, rnd(0), 3'b110}, 9); sendb({2'b11, rnd(0), 3'b110}, 8); end
                8:       begin sendb(5'b01101, 5); a = rnd(0); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24)); sendb(4'b0110, 4); end
                9:       begin sendb({3'b011, rnd(0), 3'b110}, 9); a = 1'b0; rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                10:      begin sendb({3'b011, rnd(0), 3'b110}, 9); a = 1'b0; cyc(1); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                default: sendb(rnd(0), 9);
            endcase
        end
        sendb(64'd0, 4);

        $finish;
    end

    final begin
        if (err_match) $display("Hint: Output 'match' has %0d mismatching samples.", err_match); else $display("Hint: Output 'match' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
