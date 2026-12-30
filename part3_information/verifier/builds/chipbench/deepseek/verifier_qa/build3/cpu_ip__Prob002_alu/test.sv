`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [31:0] SrcA, SrcB;
    reg [3:0] Operation;
    wire [31:0] ALUResult_ref, ALUResult_dut;
    integer errors = 0;
    integer samples = 0;
    integer i, j;

    RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (ALUResult_ref !== ALUResult_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    task automatic one(input [31:0] a, input [31:0] b, input [3:0] op);
        begin
            @(negedge clk);
            SrcA = a; SrcB = b; Operation = op;
        end
    endtask

    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        one(32'h00000000, 32'h00000000, 4'b0000);
        one(32'hffffffff, 32'h00000001, 4'b0010);
        one(32'h80000000, 32'h7fffffff, 4'b0110);
        one(32'h80000000, 32'h00000001, 4'b0111);
        one(32'h7fffffff, 32'h00000020, 4'b0100);
        one(32'h80000000, 32'h0000001f, 4'b0101);
        one(32'h00000005, 32'h00000005, 4'b1000);
        one(32'hffffffff, 32'h00000000, 4'b1100);
        one(32'h00000000, 32'hffffffff, 4'b1110);
        for (i = 0; i < 16; i = i + 1) begin
            if (i != 11) begin
                for (j = 0; j < 128; j = j + 1) begin
                    one($urandom, $urandom, i[3:0]);
                end
            end
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
