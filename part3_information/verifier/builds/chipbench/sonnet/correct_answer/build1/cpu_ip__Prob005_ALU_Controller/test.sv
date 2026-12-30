`timescale 1ns/1ps
// Testbench for the combinational ALU controller. The prompt's table covers every input combination
// (every ALUOp x Funct3 pair has a row), so all 2^12 inputs are compared, in ascending order,
// in a permuted order and as exhaustive pair transitions on a subset.
module tb;
    reg clk = 1'b0;
    always #2 clk = ~clk;

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] r_op, d_op;

    RefModule u_ref (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(r_op));
    TopModule u_dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(d_op));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if (r_op !== d_op) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ALUOp=%b Funct7=%b Funct3=%b exp=%b got=%b", $time, ALUOp, Funct7, Funct3, r_op, d_op);
            end
        end
    endtask

    task automatic apply(input [11:0] v);
        begin
            @(negedge clk);
            {ALUOp, Funct7, Funct3} = v;
            #1 check;
        end
    endtask

    integer i, j;
    integer seed = 32'h0badc0de;
    initial begin
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        // ascending, exhaustive
        for (i = 0; i < 4096; i = i + 1) apply(i[11:0]);
        // permuted order (odd multiplier -> bijection mod 4096)
        for (i = 0; i < 4096; i = i + 1) apply((i * 2053 + 77) % 4096);
        // descending
        for (i = 4095; i >= 0; i = i - 1) apply(i[11:0]);
        // transitions: for each (ALUOp,Funct3) pair x each Funct7 in the interesting set, back and forth
        for (i = 0; i < 32; i = i + 1)
            for (j = 0; j < 128; j = j + 1) begin
                apply({i[4:3], j[6:0], i[2:0]});
                apply({i[4:3] ^ 2'b11, ~j[6:0], i[2:0] ^ 3'b111});
            end
        // random
        for (i = 0; i < 4000; i = i + 1) apply($random(seed));
        @(negedge clk);
        $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
