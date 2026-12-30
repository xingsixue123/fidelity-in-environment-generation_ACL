`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).
// The provided submodules must be present in a submission with the given names and ports: one unused
// instance of each is elaborated here, so a submission lacking one of them fails to compile.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [7:0] in_A, in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_c_ref, out_c_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    // presence / port check of the provided modules (outputs unused)
    bit_8_AND   chk_and (.aANDb(),  .A(in_A), .B(in_B));
    bit_8_OR    chk_or  (.aORb(),   .A(in_A), .B(in_B));
    bit_8_ADDER chk_add (.aPlusb(), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1     chk_mux (.O(),      .I0(in_A), .I1(in_B), .sel(in_operation[1]));

    integer errors = 0, samples = 0, err_c = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(out_c_ref, out_c_dut, 8)) begin e = 1; err_c++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    task automatic apply(input [1:0] op, input [7:0] a, input [7:0] b);
        begin @(posedge clk); #1; in_operation = op; in_A = a; in_B = b; end
    endtask

    integer seed, o, i, j;
    reg [7:0] bs [0:7];
    initial begin
        seed = 32'h8b17;
        bs[0] = 8'h00; bs[1] = 8'h01; bs[2] = 8'h7F; bs[3] = 8'h80; bs[4] = 8'hFF; bs[5] = 8'hAA; bs[6] = 8'h55; bs[7] = 8'hFE;
        in_A = 0; in_B = 0; in_operation = 0;
        // every A with corner B values for every operation
        for (o = 0; o < 4; o = o + 1)
            for (j = 0; j < 8; j = j + 1)
                for (i = 0; i < 256; i = i + 1)
                    apply(o[1:0], i[7:0], bs[j]);
        // corner A x all B
        for (o = 0; o < 4; o = o + 1)
            for (j = 0; j < 8; j = j + 1)
                for (i = 0; i < 256; i = i + 1)
                    apply(o[1:0], bs[j], i[7:0]);
        // random
        repeat (6000) apply($random(seed), $random(seed), $random(seed));
        // operation changes with fixed operands
        for (i = 0; i < 16; i = i + 1) apply(i[1:0], 8'hC3, 8'h5A);
        apply(0, 0, 0);
        apply(0, 0, 0);
        $finish;
    end

    final begin
        if (err_c) $display("Hint: Output 'out_c' has %0d mismatching samples.", err_c);
        else       $display("Hint: Output 'out_c' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
