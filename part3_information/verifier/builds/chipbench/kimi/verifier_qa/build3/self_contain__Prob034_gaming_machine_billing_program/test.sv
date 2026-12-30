`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,set=0,boost=0;reg[9:0]money=0;
    wire[9:0]rr,dr;wire ry,ry2,rd,rd2;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rr),.yellow(ry),.red(rd));
    TopModule d(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(dr),.yellow(ry2),.red(rd2));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rr,ry,rd}!==({rr,ry,rd}^{dr,ry2,rd2}^{rr,ry,rd}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<3000;i=i+1)begin
            @(negedge clk);set=$urandom_range(0,3)==0;money=$urandom;boost=$urandom;
            if(i%211==0)begin set=1;money=10'h3ff;end
            if(i%211==1)begin set=1;money=10'h3ff;end
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(100)begin @(negedge clk);set=$urandom;boost=$urandom;money=$urandom;end
        #2 $finish;
    end
    initial begin #70000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
