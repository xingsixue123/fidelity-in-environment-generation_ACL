`timescale 1ns/1ps
module tb;
    reg [31:0] SrcA, SrcB;
    reg [3:0] Operation;
    wire [31:0] ALUResult_r, ALUResult_d;
    wire [31:0] all_r = ALUResult_r;
    wire [31:0] all_d = ALUResult_d;
    RefModule r(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_r));
    TopModule d(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_d));
    integer errors=0, samples=0, i;
    reg [3:0] ops [0:14];
    task check; begin
        samples = samples + 1;
        if (all_r !== all_d) begin
            errors = errors + 1;
            if (errors <= 10) $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h",$time,Operation,SrcA,SrcB,all_r,all_d);
        end
    end endtask
    initial begin
        ops[0]=4'b0000; ops[1]=4'b0001; ops[2]=4'b0010; ops[3]=4'b0011; ops[4]=4'b0100;
        ops[5]=4'b0101; ops[6]=4'b0110; ops[7]=4'b0111; ops[8]=4'b1000; ops[9]=4'b1001;
        ops[10]=4'b1010; ops[11]=4'b1100; ops[12]=4'b1101; ops[13]=4'b1110; ops[14]=4'b1111;
        SrcA=0; SrcB=0; Operation=0;
        for (i=0;i<15;i=i+1) begin
            Operation=ops[i]; SrcA=32'h80000000; SrcB=32'h7fffffff; #1; check;
            SrcA=32'hffffffff; SrcB=32'h00000001; #1; check;
            SrcA=0; SrcB=0; #1; check;
        end
        for (i=0;i<2000;i=i+1) begin
            Operation=ops[$urandom%15];
            SrcA=$urandom; SrcB=$urandom;
            #1; check;
        end
        for (i=0;i<200;i=i+1) begin
            Operation=ops[$urandom%15];
            SrcA=($urandom%3==0)?32'h80000000:($urandom%3==0)?32'h7fffffff:$urandom;
            SrcB=($urandom%3==0)?32'hffffffff:($urandom%3==0)?32'h00000001:$urandom;
            #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
