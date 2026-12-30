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
    reg valid_in;
    reg [23:0] data_in;
    wire valid_out_ref;
    wire valid_out_dut;
    wire [127:0] data_out_ref;
    wire [127:0] data_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));

    integer errors = 0, samples = 0;
    integer err_valid_out = 0;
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
        if (bad_bits(valid_out_ref, valid_out_dut, 1)) begin e = 1'b1; err_valid_out++; end
        if (bad_bits(data_out_ref, data_out_dut, 128)) begin e = 1'b1; err_data_out++; end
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
    function automatic [23:0] rd24(input int unused);
        reg [31:0] q;
        begin
            q = rnd(0);
            rd24 = {q[15:0], rnd(0) >> 24};
        end
    endfunction
    task automatic rseg(input int n, input int pv, input int rr);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                valid_in = (rnd(0) % 100) < pv;
                data_in  = rd24(0);
                if (rr != 0 && rnd(0) % rr == 0) rst_pulse(1.3 + (rnd(0) % 6), 0.4 + (rnd(0) % 24));
                else cyc(1);
            end
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        rst_n = 1'd1;
        valid_in = 1'd0;
        data_in = 24'd0;
        #2 rst_n = 1'b0;
        cyc(3);
        rst_n = 1'b1;

        cyc(2);
        // continuous valid inputs: three complete 16-word rounds and a bit more
        rseg(120, 100, 0);
        valid_in = 1'b0; cyc(3);
        // inputs with gaps
        rseg(500, 50, 0);
        rseg(500, 85, 0);
        rseg(500, 15, 0);
        // asynchronous reset after k valid inputs (round restarts), data present across the release
        for (k = 1; k <= 17; k = k + 1) begin
            valid_in = 1'b1;
            for (j = 0; j < k; j = j + 1) begin data_in = rd24(0); cyc(1); end
            if (k % 2) rst_pulse(2.0, 3.0); else rst_pulse(3.3, 14.0);
            rseg(50, 100, 0);
        end
        // reset while valid_out is high
        valid_in = 1'b1;
        for (j = 0; j < 6; j = j + 1) begin data_in = rd24(0); cyc(1); end
        valid_in = 1'b0;
        rst_pulse(2.0, 3.0);
        rseg(40, 100, 0);
        rst_pulse(2.0, 33.0);
        rseg(40, 100, 0);
        // random with resets
        rseg(3000, 70, 150);
        rseg(3000, 100, 400);
        rseg(2000, 30, 300);
        valid_in = 1'b0; cyc(6);

        $finish;
    end

    final begin
        if (err_valid_out) $display("Hint: Output 'valid_out' has %0d mismatching samples.", err_valid_out); else $display("Hint: Output 'valid_out' has no mismatches.");
        if (err_data_out) $display("Hint: Output 'data_out' has %0d mismatching samples.", err_data_out); else $display("Hint: Output 'data_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
