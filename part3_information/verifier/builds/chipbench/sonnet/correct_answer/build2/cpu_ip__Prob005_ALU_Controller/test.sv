`timescale 1ns/1ps
// Testbench for the ALU control decoder: the whole input space (2 x 8 x 128 combinations) is specified by the
// prompt table, so it is applied exhaustively (twice, in two different orders).
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg [1:0] ALUOp;
    reg [6:0] Funct7;
    reg [2:0] Funct3;
    wire [3:0] op_ref, op_dut;

    RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_ref));
    TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_dut));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if (op_ref !== op_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ALUOp=%b F3=%b F7=%b ref=%b dut=%b", $time, ALUOp, Funct3, Funct7, op_ref, op_dut);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic apply(input [1:0] aop, input [2:0] f3, input [6:0] f7);
        begin
            @(posedge clk); #3;
            ALUOp = aop; Funct3 = f3; Funct7 = f7;
        end
    endtask

    integer i, j, k;
    reg [31:0] rs = 32'h6A09E667;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; ALUOp = 2'd0; Funct7 = 7'd0; Funct3 = 3'd0;
        // exhaustive, ALUOp slowest
        for (i = 0; i < 4; i = i + 1)
            for (j = 0; j < 8; j = j + 1)
                for (k = 0; k < 128; k = k + 1)
                    apply(i[1:0], j[2:0], k[6:0]);
        // exhaustive again, Funct7 slowest (different transition pattern)
        for (k = 127; k >= 0; k = k - 1)
            for (j = 7; j >= 0; j = j - 1)
                for (i = 3; i >= 0; i = i - 1)
                    apply(i[1:0], j[2:0], k[6:0]);
        // random walk
        for (i = 0; i < 2000; i = i + 1) begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            apply(rs[1:0], rs[10:8], rs[22:16]);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
