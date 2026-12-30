`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [1:0] ALUOp,
    output logic [6:0] Funct7,
    output logic [2:0] Funct3
);
    integer i, j, k;
    initial begin
        ALUOp=0; Funct7=0; Funct3=0;
        @(posedge clk);
        for (i = 0; i < 4; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                for (k = 0; k < 8; k = k + 1) begin
                    @(posedge clk);
                    ALUOp <= i[1:0];
                    Funct3 <= j[2:0];
                    Funct7 <= k * 7'd16;
                end
                @(posedge clk); ALUOp <= i[1:0]; Funct3 <= j[2:0]; Funct7 <= 7'b0000000;
                @(posedge clk); ALUOp <= i[1:0]; Funct3 <= j[2:0]; Funct7 <= 7'b0100000;
            end
        repeat (300) @(posedge clk) begin
            ALUOp <= $urandom;
            Funct3 <= $urandom;
            Funct7 <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3));
    RefModule r(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(ref_o));
    TopModule d(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dut_o));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_o !== dut_o) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
