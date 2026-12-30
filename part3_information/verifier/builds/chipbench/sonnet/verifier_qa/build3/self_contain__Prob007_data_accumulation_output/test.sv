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
    reg [7:0] data_in;
    reg valid_a;
    reg ready_b;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [9:0] data_out_ref;
    wire [9:0] data_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    integer errors = 0, samples = 0;
    integer err_ready_a = 0;
    integer err_valid_b = 0;
    integer err_data_out = 0;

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
        if (bad_bits(ready_a_ref, ready_a_dut, 1)) begin e = 1'b1; err_ready_a++; end
        if (bad_bits(valid_b_ref, valid_b_dut, 1)) begin e = 1'b1; err_valid_b++; end
        if (bad_bits(data_out_ref, data_out_dut, 10)) begin e = 1'b1; err_data_out++; end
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
    reg [7:0]  dd;
    function automatic [7:0] rdata(input int unused);
        reg [31:0] q;
        begin
            q = rnd(0);
            if (q[2:0] == 0)      rdata = 8'hFF;
            else if (q[2:0] == 1) rdata = 8'h00;
            else                  rdata = q[15:8];
        end
    endfunction
    // n cycles: valid_a high with pv percent, ready_b high with pb percent; 1/rr chance of a reset pulse per cycle
    task automatic rseg(input int n, input int pv, input int pb, input int rr);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                valid_a = (rnd(0) % 100) < pv;
                ready_b = (rnd(0) % 100) < pb;
                data_in = rdata(0);
                if (rr != 0 && rnd(0) % rr == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
                else cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        data_in = 8'd0;
        valid_a = 1'd0;
        ready_b = 1'd0;

        ready_b = 1'b1;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;
        cyc(2);
        // full speed: upstream and downstream always ready
        valid_a = 1'b1; ready_b = 1'b1;
        data_in = 8'd1; cyc(1); data_in = 8'd2; cyc(1); data_in = 8'd3; cyc(1); data_in = 8'd4; cyc(1);
        data_in = 8'hFF; cyc(1); data_in = 8'hFF; cyc(1); data_in = 8'hFF; cyc(1); data_in = 8'hFF; cyc(1);
        rseg(200, 100, 100, 0);
        // downstream stalled: groups complete, valid_b stays high, ready_a goes low
        valid_a = 1'b1; ready_b = 1'b0;
        rseg(1, 100, 0, 0);
        rseg(40, 100, 0, 0);
        rseg(10, 100, 100, 0);
        rseg(40, 100, 0, 0);
        rseg(20, 0, 0, 0);
        rseg(10, 100, 100, 0);
        // downstream ready a single cycle at a time
        for (k = 0; k < 40; k = k + 1) begin
            rseg(1 + rnd(0) % 8, 100, 0, 0);
            rseg(1, 100, 100, 0);
        end
        // random mixes
        rseg(1500, 50, 50, 0);
        rseg(1500, 90, 20, 0);
        rseg(1500, 20, 90, 0);
        rseg(1500, 100, 70, 0);
        rseg(1500, 70, 100, 0);
        rseg(1000, 100, 5, 0);
        // asynchronous resets: mid group, while valid_b is high and stalled, with valid_a high across the release
        for (k = 0; k < 12; k = k + 1) begin
            valid_a = 1'b1; ready_b = 1'b1;
            for (j = 0; j < k; j = j + 1) begin data_in = rdata(0); cyc(1); end
            if (k % 3 == 0) begin ready_b = 1'b0; end
            if (k % 2) rst_pulse(2.0, 3.0); else rst_pulse(3.3, 14.0);
            rseg(14, 100, 100, 0);
        end
        valid_a = 1'b1; ready_b = 1'b0; data_in = 8'hFF;
        cyc(8);                       // a full group is waiting at the output (valid_b high, ready_b low)
        rst_pulse(2.0, 3.0);
        rseg(12, 100, 100, 0);
        valid_a = 1'b1; ready_b = 1'b0; data_in = 8'hF0;
        cyc(6);
        rst_pulse(2.0, 33.0);
        rseg(30, 100, 100, 0);
        // random with resets
        rseg(2000, 70, 60, 50);
        rseg(2000, 100, 100, 70);
        rseg(2000, 90, 20, 90);
        valid_a = 1'b0; ready_b = 1'b1; cyc(6);

        $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output 'ready_a' has %0d mismatching samples.", err_ready_a); else $display("Hint: Output 'ready_a' has no mismatches.");
        if (err_valid_b) $display("Hint: Output 'valid_b' has %0d mismatching samples.", err_valid_b); else $display("Hint: Output 'valid_b' has no mismatches.");
        if (err_data_out) $display("Hint: Output 'data_out' has %0d mismatching samples.", err_data_out); else $display("Hint: Output 'data_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
