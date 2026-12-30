`timescale 1ns/1ps
module tb;
    reg [1:0] ALUOp;
    reg [6:0] Funct7;
    reg [2:0] Funct3;
    wire [3:0] ref_op,dut_op;
    integer errors=0,samples=0,i;
    RefModule r(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(ref_op));
    TopModule d(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(dut_op));
    initial begin
        for(i=0;i<2048;i=i+1) begin
            ALUOp=$urandom; Funct3=$urandom;
            case(i%4)
                0: Funct7=0;
                1: Funct7=7'b0100000;
                default: Funct7=$urandom;
            endcase
            #1; samples=samples+1;
            if(ref_op !== (ref_op^dut_op^ref_op)) errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
