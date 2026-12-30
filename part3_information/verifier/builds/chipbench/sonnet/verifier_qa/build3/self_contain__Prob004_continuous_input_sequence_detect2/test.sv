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
    reg data_valid;
    wire match_ref;
    wire match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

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

    integer k, j;
    reg [31:0] r;
    // present one (data, data_valid) pair for one clock cycle
    task automatic put(input d, input v);
        begin
            data = d; data_valid = v;
            cyc(1);
        end
    endtask
    // send the n low bits of s (MSB first) as valid bits
    task automatic seqv(input [31:0] s, input int n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) put(s[i], 1'b1);
        end
    endtask
    // like seqv but with random invalid cycles (random data) between the bits: gap = percent chance
    task automatic seqg(input [31:0] s, input int n, input int gap);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) begin
                while (rnd(0) % 100 < gap) put(rnd(0), 1'b0);
                put(s[i], 1'b1);
            end
        end
    endtask
    // random segment: pv percent valid, p1 percent ones, n cycles, 1/rr chance of a reset pulse per cycle
    task automatic rseg(input int n, input int pv, input int p1, input int rr);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                data = (rnd(0) % 100) < p1;
                data_valid = (rnd(0) % 100) < pv;
                if (rr != 0 && rnd(0) % rr == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
                else cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        data = 1'd0;
        data_valid = 1'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        put(0, 0); put(1, 0); put(0, 0);
        seqv(4'b0110, 4); put(1'b1, 1'b0); put(1'b1, 1'b0);              // simple match
        seqv(4'b0110, 4); put(1'b0, 1'b0); put(1'b0, 1'b0);              // invalid cycle in the match cycle
        seqv(4'b0110, 4); seqv(4'b1, 1); seqv(4'b0, 1); put(0, 0);       // valid 1 in the match cycle
        seqv(8'b0110_0110, 8); put(1'b1, 1'b0); put(1'b1, 1'b0);         // valid 0 in the match cycle starts the next 0110
        seqv(12'b0110_0110_0110, 12); put(1'b1, 1'b0);
        seqv(7'b0110110, 7); put(1'b1, 1'b0); put(1'b1, 1'b0);           // overlapped 0110110 : one match only
        seqv(8'b0110_1100, 8); put(1'b1, 1'b0);
        seqv(8'b0011_0110, 8); put(1'b1, 1'b0);
        seqv(8'b0101_1010, 8); put(1'b1, 1'b0);
        seqv(8'b0111_0110, 8); put(1'b1, 1'b0);
        seqv(5'b01110, 5); seqv(5'b00110, 5); put(1'b1, 1'b0);
        // invalid cycles inside the sequence (ignored, the detector holds)
        seqg(4'b0110, 4, 60); put(1'b1, 1'b0);
        seqg(4'b0110, 4, 60); put(1'b1, 1'b0);
        seqg(8'b0110_0110, 8, 40); put(1'b1, 1'b0);
        for (k = 0; k < 60; k = k + 1) begin
            seqg(4'b0110, 4, 50); put(1'b1, 1'b0); put(1'b0, 1'b0);
        end
        // all valid 8-bit streams, followed by one invalid cycle
        for (k = 0; k < 256; k = k + 1) begin
            seqv(k[7:0], 8); put(1'b1, 1'b0);
        end
        // every 8-bit stream, with invalid cycles inserted
        for (k = 0; k < 256; k = k + 1) begin
            seqg(k[7:0], 8, 35); put(1'b1, 1'b0);
        end
        // asynchronous reset pulses: while match is high, mid sequence, before the sequence ends
        seqv(4'b0110, 4); put(1'b1, 1'b0);
        rst_pulse(2.0, 3.0);
        put(1'b1, 1'b0); put(1'b0, 1'b0);
        seqv(4'b0110, 4); data = 1'b0; data_valid = 1'b0;
        rst_pulse(2.0, 3.0);
        put(1'b0, 1'b0);
        seqv(3'b011, 3); data = 1'b0; data_valid = 1'b1;
        rst_pulse(2.0, 3.0);
        seqv(1'b0, 1); put(1'b1, 1'b0);
        seqv(3'b011, 3);
        rst_pulse(2.0, 25.0);
        seqv(4'b0110, 4); put(1'b1, 1'b0);
        // random sections
        rseg(1500, 50, 50, 0);
        rseg(1500, 80, 50, 0);
        rseg(1000, 20, 50, 0);
        rseg(1500, 90, 40, 0);
        rseg(1500, 70, 55, 60);
        rseg(1500, 100, 50, 80);
        // directed insertions inside random traffic
        for (k = 0; k < 500; k = k + 1) begin
            r = rnd(0);
            if (r[1:0] == 0) seqg(4'b0110, 4, 40);
            else if (r[1:0] == 1) seqg(8'b0110_0110, 8, 30);
            else if (r[1:0] == 2) rseg(1 + rnd(0) % 8, 60, 50, 0);
            else begin seqg(4'b0110, 4, 30); data = rnd(0); data_valid = rnd(0); rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 14)); end
        end
        put(1'b0, 1'b0); put(1'b0, 1'b0);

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
