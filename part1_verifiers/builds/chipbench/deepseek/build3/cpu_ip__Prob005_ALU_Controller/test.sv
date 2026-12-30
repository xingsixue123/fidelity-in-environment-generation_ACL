`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [1:0] ALUOp; reg [6:0] Funct7; reg [2:0] Funct3;
    wire [3:0] o1,o2; integer errors=0,samples=0,i,j;
    RefModule r(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(o1));
    TopModule d(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(o2));
    always @(posedge clk) begin #1; samples=samples+1;
        if(o1!==o2) begin errors=errors+1; if(errors<5) $display("bad aluop=%b f7=%b f3=%b ref=%b dut=%b",ALUOp,Funct7,Funct3,o1,o2); end
    end
    initial begin
        ALUOp=0; Funct7=0; Funct3=0;
        for(i=0;i<4;i=i+1) for(j=0;j<8;j=j+1) begin
            @(negedge clk); ALUOp=i[1:0]; Funct3=j[2:0]; Funct7=7'b0100000;
            @(negedge clk); Funct7=7'b0000000;
            @(negedge clk); Funct7=$urandom;
        end
        repeat(3) @(negedge clk); $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
