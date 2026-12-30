`timescale 1ns/1ps
module tb;reg clk=0,rst_n,vld_in;reg[7:0]A,B;wire[15:0]lr,ld;wire[7:0]mr,md;wire vr,vd;integer errors=0,samples=0,i;always #5 clk=~clk;RefModule x(clk,rst_n,A,B,vld_in,lr,mr,vr);TopModule y(clk,rst_n,A,B,vld_in,ld,md,vd);
always@(posedge clk or negedge clk)begin#1;samples=samples+1;if(vr!==vd)errors=errors+1;else if(vr&&({lr,mr}!=={ld,md}))errors=errors+1;end
task send(input[7:0]aa,input[7:0]bb);begin@(negedge clk);A=aa;B=bb;vld_in=1;@(negedge clk);vld_in=0;end endtask
initial begin rst_n=0;vld_in=0;A=0;B=0;#1;if(vr!==vd)errors=errors+1;repeat(2)@(negedge clk);rst_n=1;send(12,18);repeat(30)@(negedge clk);send(255,1);repeat(30)begin send($urandom,$urandom);end send(0,7);repeat(300)@(negedge clk);$finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
