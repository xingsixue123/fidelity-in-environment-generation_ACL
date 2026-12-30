`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,data=0;
    wire rm,rn,dm,dn;
    integer errors=0,samples=0,i,j;
    reg [5:0] word;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(rm),.not_match(rn));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.match(dm),.not_match(dn));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rm,rn}!==({rm,rn}^{dm,dn}^{rm,rn}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<200;i=i+1)begin
            case(i%5)0:word=6'b011100;1:word=6'b111100;2:word=6'b011101;default:word=$urandom;endcase
            for(j=5;j>=0;j=j-1)begin @(negedge clk);data=word[j];end
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<60;i=i+1)begin @(negedge clk);data=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
