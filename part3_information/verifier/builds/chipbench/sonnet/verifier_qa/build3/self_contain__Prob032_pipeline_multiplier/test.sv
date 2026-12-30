`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
// mul_a and mul_b are held at 0 for the whole time rst_n is low (every reset spans at least one rising edge).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] mul_out_ref, mul_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    integer errors = 0, samples = 0, err_out = 0;
    integer seed = 32'h0badcafe;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(mul_out_ref, mul_out_dut, 8)) begin e = 1'b1; err_out++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    integer i, j, r;
    initial begin
        mul_a = 4'd0; mul_b = 4'd0;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        cyc(3);
        rst_n = 1'b1;
        // immediately after release: first edge after release must still give 0
        mul_a = 4'd13; mul_b = 4'd11; cyc(1);
        mul_a = 4'd0;  mul_b = 4'd0;  cyc(5);
        // exhaustive, back to back (one new pair per cycle)
        for (i = 0; i < 256; i++) begin
            mul_a = i[7:4]; mul_b = i[3:0]; cyc(1);
        end
        mul_a = 4'd0; mul_b = 4'd0; cyc(4);
        // transposed order, every pair held for two cycles
        for (i = 0; i < 256; i++) begin
            mul_a = i[3:0]; mul_b = i[7:4]; cyc(2);
        end
        // held for three cycles
        mul_a = 4'd15; mul_b = 4'd15; cyc(3);
        mul_a = 4'd1;  mul_b = 4'd15; cyc(3);
        mul_a = 4'd0;  mul_b = 4'd15; cyc(3);
        mul_a = 4'd15; mul_b = 4'd0;  cyc(3);
        // random throughput
        for (i = 0; i < 1500; i++) begin
            r = $random(seed);
            mul_a = r[3:0]; mul_b = r[11:8];
            cyc(1);
        end
        // resets in the middle of a stream
        mul_a = 4'd7; mul_b = 4'd9; cyc(1);
        mul_a = 4'd15; mul_b = 4'd15; cyc(1);
        #3 begin rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0; end     // between edges, with products in flight
        cyc(1);
        #2 rst_n = 1'b1;
        mul_a = 4'd12; mul_b = 4'd5;
        cyc(1); mul_a = 4'd3; mul_b = 4'd3; cyc(1); mul_a = 4'd15; mul_b = 4'd14; cyc(6);
        // reset one cycle after the stream starts, two edges long, released between edges
        mul_a = 4'd9; mul_b = 4'd9; cyc(1);
        #5 begin rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0; end
        cyc(2);
        #3 rst_n = 1'b1;
        cyc(1);
        mul_a = 4'd15; mul_b = 4'd15; cyc(1);
        mul_a = 4'd6; mul_b = 4'd7; cyc(5);
        // random streams with random resets (reset spans at least one edge, inputs 0 in reset)
        for (j = 0; j < 20; j++) begin
            for (i = 0; i < 40; i++) begin
                r = $random(seed);
                mul_a = r[3:0]; mul_b = r[11:8];
                cyc(1);
            end
            r = $random(seed);
            #(2 + r[1:0]) begin rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0; end
            cyc(1 + r[3]);
            if (r[4]) #(2 + r[6:5]);
            rst_n = 1'b1;
            if (r[7]) begin mul_a = r[15:12]; mul_b = r[19:16]; end
        end
        cyc(6);
        $finish;
    end

    final begin
        if (err_out) $display("Hint: Output 'mul_out' has %0d mismatching samples.", err_out);
        else         $display("Hint: Output 'mul_out' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
