`timescale 1ns/1ps
module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [31:0] SrcA, SrcB;
    reg [3:0] Operation;
    wire [31:0] r1, r2;
    integer errors = 0, samples = 0, i;
    RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r1));
    TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r2));
    always @(posedge clk) begin
        #1; samples = samples + 1;
        if (r1 !== r2) begin errors = errors + 1; if (errors < 5) $display("mismatch op=%b A=%h B=%h ref=%h dut=%h", Operation, SrcA, SrcB, r1, r2); end
    end
    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        for (i = 0; i < 16; i = i + 1) begin
            if (i != 11) begin
                @(negedge clk); Operation = i[3:0]; SrcA = 32'h8000_0001 ^ (i * 32'h1020_3041); SrcB = 32'h0000_001f + i*7;
                @(negedge clk); SrcA = 32'hffff_ffff; SrcB = 32'h8000_0000;
                @(negedge clk); SrcA = $urandom; SrcB = $urandom;
            end
        end
        repeat (3) @(negedge clk); $finish;
    end
    initial begin #50000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
