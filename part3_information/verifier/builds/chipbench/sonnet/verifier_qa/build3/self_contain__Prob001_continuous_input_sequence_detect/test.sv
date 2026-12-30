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
    reg [7:0]  pat;
    // send the n low bits of v, MSB first, one bit per clock cycle on a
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

        sendb(64'd0, 10);
        sendb(8'b01110001, 8);  sendb(64'd0, 4);
        sendb(8'b01110001, 8);  sendb(8'b01110001, 8);  sendb(64'd0, 3);       // back to back
        sendb(8'b01110001, 8);  sendb(6'b110001, 6);    sendb(64'd0, 3);       // overlapped by two bits
        sendb(8'b01110001, 8);  sendb(6'b110001, 6);    sendb(6'b110001, 6);  sendb(64'd0, 3);
        sendb(64'hFFFF, 12);
        sendb(8'b01110001, 8);  sendb(64'hFF, 8);
        // reset between two edges (released before the next edge), then immediately the last 7 pattern bits:
        // the cleared MSB of the shift register is part of the match, so a_tem must be cleared by the reset
        #2 rst_n = 1'b0; #3 rst_n = 1'b1;
        sendb(7'b1110001, 7);  sendb(64'd0, 4);
        sendb(64'hFF, 9);
        #2 rst_n = 1'b0; #3 rst_n = 1'b1;
        sendb(7'b1110001, 7);  sendb(64'd0, 4);
        // near misses: every single-bit flip of the pattern
        for (k = 0; k < 8; k = k + 1) begin
            pat = 8'b01110001 ^ (8'd1 << k);
            sendb(pat, 8);
            sendb(64'd0, 2);
        end
        // match flag high, then an asynchronous reset between two clock edges
        sendb(8'b01110001, 8); a = 1'b0; cyc(1);
        rst_pulse(2.0, 3.0);
        sendb(64'd0, 3);
        // reset right after the register captured the pattern (match would rise at the next edge)
        sendb(8'b01110001, 8); a = 1'b0;
        rst_pulse(2.0, 3.0);
        sendb(64'd0, 3);
        // half a pattern, reset pulse between edges (a=0 shifted in at the next edge), second half
        sendb(4'b0111, 4); a = 1'b0;
        rst_pulse(2.0, 3.0);
        sendb(3'b001, 3);  sendb(64'd0, 3);
        // half a pattern, reset held across several edges, then the rest
        sendb(4'b0111, 4); a = 1'b0;
        rst_pulse(2.0, 22.0);
        sendb(4'b0001, 4); sendb(64'd0, 3);
        // pattern while reset is low is not seen
        sendb(8'b01110001, 4);
        rst_pulse(2.0, 40.0);
        sendb(64'd0, 3);
        // random section with inserted patterns, near misses and asynchronous reset pulses
        for (k = 0; k < 1500; k = k + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1, 2: sendb(rnd(0), 1 + rnd(0) % 12);
                3, 4, 5: sendb(8'b01110001, 8);
                6, 7:    begin pat = 8'b01110001 ^ (8'd1 << (rnd(0) % 8)); sendb(pat, 8); end
                8:       begin sendb(8'b01110001, 8); sendb(6'b110001, 6); end
                9:       begin sendb(4'b0111, 4); a = rnd(0); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24)); sendb(4'b0001, 4); end
                10:      begin sendb(8'b01110001, 8); a = 1'b0; rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                11:      begin sendb(8'b01110001, 8); a = 1'b0; cyc(1); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
                default: sendb(rnd(0), 8);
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
