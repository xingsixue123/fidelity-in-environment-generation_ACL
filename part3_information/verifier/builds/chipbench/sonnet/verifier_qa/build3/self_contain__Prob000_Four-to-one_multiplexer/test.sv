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

    reg [1:0] d0;
    reg [1:0] d1;
    reg [1:0] d2;
    reg [1:0] d3;
    reg [1:0] sel;
    wire [1:0] mux_out_ref;
    wire [1:0] mux_out_dut;

    RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    integer errors = 0, samples = 0;
    integer err_mux_out = 0;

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
        if (bad_bits(mux_out_ref, mux_out_dut, 2)) begin e = 1'b1; err_mux_out++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end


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

    integer i;
    reg [31:0] r;

    // ---------------- stimulus ----------------
    initial begin
        d0 = 2'd0;
        d1 = 2'd0;
        d2 = 2'd0;
        d3 = 2'd0;
        sel = 2'd0;

        // the example of the prompt
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        cyc(2);
        sel = 2'd1; cyc(1);
        sel = 2'd2; cyc(1);
        sel = 2'd3; cyc(1);
        sel = 2'd0; cyc(1);
        // exhaustive: every combination of d0..d3, sel (1024) , one per cycle
        for (i = 0; i < 1024; i = i + 1) begin
            {d0, d1, d2, d3, sel} = i[9:0];
            cyc(1);
        end
        // random, with extra input changes inside the cycle (the mux is combinational)
        for (i = 0; i < 3000; i = i + 1) begin
            r = rnd(0);
            {d0, d1, d2, d3, sel} = r[9:0];
            if (r[12]) begin
                #5;
                r = rnd(0);
                {d0, d1, d2, d3, sel} = r[9:0];
                if (r[13]) begin
                    #2;
                    r = rnd(0);
                    sel = r[1:0];
                end
            end
            cyc(1);
        end

        $finish;
    end

    final begin
        if (err_mux_out) $display("Hint: Output 'mux_out' has %0d mismatching samples.", err_mux_out); else $display("Hint: Output 'mux_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
