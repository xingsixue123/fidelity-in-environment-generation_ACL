`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [31:0] SrcA, SrcB,
    output logic [3:0] Operation
);
    integer i, j;
    initial begin
        SrcA=0; SrcB=0; Operation=0;
        @(posedge clk);
        for (i = 0; i < 16; i = i + 1) begin
            for (j = 0; j < 20; j = j + 1) begin
                @(posedge clk);
                Operation <= i[3:0];
                SrcA <= $urandom;
                SrcB <= $urandom;
            end
        end
        repeat (300) @(posedge clk) begin
            Operation <= $urandom;
            SrcA <= $urandom;
            SrcB <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [31:0] SrcA, SrcB;
    logic [3:0] Operation;
    logic [31:0] ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .SrcA(SrcA), .SrcB(SrcB), .Operation(Operation));
    RefModule r(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ref_o));
    TopModule d(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dut_o));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_o !== dut_o) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
