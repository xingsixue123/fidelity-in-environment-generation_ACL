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
    reg data;
    wire match_ref;
    wire match_dut;
    wire not_match_ref;
    wire not_match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    integer errors = 0, samples = 0;
    integer err_match = 0;
    integer err_not_match = 0;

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
        if (bad_bits(not_match_ref, not_match_dut, 1)) begin e = 1'b1; err_not_match++; end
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

    integer k, g;
    reg [31:0] r;
    reg [5:0]  grp;
    task automatic sendb(input [63:0] v, input int n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) begin
                data = v[i];
                cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        data = 1'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        // every 6-bit group value, back to back (continuous groups aligned to the reset release)
        for (g = 0; g < 64; g = g + 1) sendb(g, 6);
        // matching groups, repeated and mixed with every single flip
        sendb(6'b011100, 6); sendb(6'b011100, 6); sendb(6'b011100, 6);
        for (g = 0; g < 6; g = g + 1) begin
            grp = 6'b011100 ^ (6'd1 << g);
            sendb(6'b011100, 6); sendb(grp, 6);
        end
        // groups made of the sequence shifted by one bit (a sliding detector would match)
        sendb(12'b0011_1000_1110, 12); sendb(12'b1011_1001_1100, 12);
        sendb(18'b001110_011100_001110, 18);
        // asynchronous reset in the middle of a group: the next bit starts a new group
        for (k = 1; k <= 5; k = k + 1) begin
            sendb(6'b011100 >> (6 - k), k);
            data = 1'b0;
            rst_pulse(2.0, 3.0);
            sendb(6'b011100, 6); sendb(6'b011100, 6); sendb(6'b111111, 6);
        end
        // reset held across edges
        sendb(3'b011, 3);
        rst_pulse(2.0, 25.0);
        sendb(6'b011100, 6); sendb(6'b011100, 6);
        // reset while match / not_match is high (outputs must drop at once)
        sendb(6'b011100, 6); data = 1'b0;
        rst_pulse(2.0, 3.0);
        sendb(6'b011100, 6); sendb(6'b000000, 6); data = 1'b1;
        rst_pulse(2.0, 3.0);
        sendb(6'b011100, 6); data = 1'b0;
        rst_pulse(2.0, 21.0);
        sendb(6'b011100, 6); sendb(6'b000001, 6);
        // random section: mostly near matches
        for (k = 0; k < 1500; k = k + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1, 2, 3: sendb(6'b011100, 6);
                4, 5, 6:    begin grp = 6'b011100 ^ (6'd1 << (rnd(0) % 6)); sendb(grp, 6); end
                7:          begin grp = 6'b011100 ^ (6'd1 << (rnd(0) % 6)) ^ (6'd1 << (rnd(0) % 6)); sendb(grp, 6); end
                8:          sendb(rnd(0), 1 + rnd(0) % 5);
                9:          begin sendb(rnd(0), 1 + rnd(0) % 5); data = rnd(0); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24)); end
                10:         begin sendb(6'b011100, 6); data = rnd(0); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                11:         begin sendb(6'b011100, 6); data = rnd(0); cyc(1); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                default:    sendb(rnd(0), 6);
            endcase
        end
        sendb(64'd0, 8);

        $finish;
    end

    final begin
        if (err_match) $display("Hint: Output 'match' has %0d mismatching samples.", err_match); else $display("Hint: Output 'match' has no mismatches.");
        if (err_not_match) $display("Hint: Output 'not_match' has %0d mismatching samples.", err_not_match); else $display("Hint: Output 'not_match' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
