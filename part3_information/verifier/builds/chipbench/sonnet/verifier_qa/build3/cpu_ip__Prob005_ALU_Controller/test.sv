`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).  All 4*8*128 input combinations are applied.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] Operation_ref, Operation_dut;

    RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    integer errors = 0, samples = 0, err_op = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(Operation_ref, Operation_dut, 4)) begin e = 1; err_op++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    task automatic apply(input [1:0] op, input [6:0] f7, input [2:0] f3);
        begin @(posedge clk); #1; ALUOp = op; Funct7 = f7; Funct3 = f3; end
    endtask

    integer a, f3, f7, seed;
    initial begin
        seed = 32'h77aa;
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        for (a = 0; a < 4; a = a + 1)
            for (f3 = 0; f3 < 8; f3 = f3 + 1)
                for (f7 = 0; f7 < 128; f7 = f7 + 1)
                    apply(a[1:0], f7[6:0], f3[2:0]);
        // reversed order and random order (changes in several inputs at once)
        for (a = 3; a >= 0; a = a - 1)
            for (f3 = 7; f3 >= 0; f3 = f3 - 1)
                for (f7 = 127; f7 >= 0; f7 = f7 - 1)
                    if ((f7 % 8) == 0 || f7 == 127 || f7 == 32 || f7 == 1)
                        apply(a[1:0], f7[6:0], f3[2:0]);
        repeat (2000) apply($random(seed), $random(seed), $random(seed));
        apply(0, 0, 0);
        apply(0, 0, 0);
        $finish;
    end

    final begin
        if (err_op) $display("Hint: Output 'Operation' has %0d mismatching samples.", err_op);
        else        $display("Hint: Output 'Operation' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
