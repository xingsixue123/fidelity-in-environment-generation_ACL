`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).
// A submission must contain the provided decoder_38 module (same name and ports): one unused instance
// of it is elaborated here, so a submission without it (or with different ports) fails to compile.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    // presence / port check of the provided module (outputs unused)
    decoder_38 chk_decoder (.E(1'b1), .A0(Ci), .A1(B), .A2(A),
                            .Y0n(), .Y1n(), .Y2n(), .Y3n(), .Y4n(), .Y5n(), .Y6n(), .Y7n());

    integer errors = 0, samples = 0, err_d = 0, err_co = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(D_ref,  D_dut,  1)) begin e = 1; err_d++;  end
        if (bad_bits(Co_ref, Co_dut, 1)) begin e = 1; err_co++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    task automatic apply(input [2:0] v);
        begin @(posedge clk); #1; {A, B, Ci} = v; end
    endtask

    integer i, j, seed;
    initial begin
        seed = 32'h51ab;
        {A, B, Ci} = 3'b000;
        // every transition between every pair of input vectors
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                apply(i[2:0]);
                apply(j[2:0]);
            end
        // counting up and down
        for (i = 0; i < 16; i = i + 1) apply(i[2:0]);
        for (i = 15; i >= 0; i = i - 1) apply(i[2:0]);
        // random
        repeat (500) apply($random(seed));
        apply(3'b000);
        apply(3'b000);
        $finish;
    end

    final begin
        if (err_d)  $display("Hint: Output 'D' has %0d mismatching samples.", err_d);   else $display("Hint: Output 'D' has no mismatches.");
        if (err_co) $display("Hint: Output 'Co' has %0d mismatching samples.", err_co); else $display("Hint: Output 'Co' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
