`timescale 1ns/1ps
module tb;reg clk=0,rst_n,winc,rinc;reg[7:0]wdata;wire fr,er,fd,ed;wire[7:0]rr,rd;wire f4,e4,f4d,e4d,f32,e32,f32d,e32d;wire[7:0]r4,d4,r32,d32;integer errors=0,samples=0,i;always #5 clk=~clk;
RefModule x(clk,rst_n,winc,rinc,wdata,fr,er,rr);TopModule y(clk,rst_n,winc,rinc,wdata,fd,ed,rd);
RefModule#(.WIDTH(8),.DEPTH(4))x4(clk,rst_n,winc,rinc,wdata,f4,e4,r4);TopModule#(.WIDTH(8),.DEPTH(4))y4(clk,rst_n,winc,rinc,wdata,f4d,e4d,d4);
RefModule#(.WIDTH(8),.DEPTH(32))x32(clk,rst_n,winc,rinc,wdata,f32,e32,r32);TopModule#(.WIDTH(8),.DEPTH(32))y32(clk,rst_n,winc,rinc,wdata,f32d,e32d,d32);
always@(posedge clk or negedge clk)begin#1;samples=samples+1;if({fr,er,f4,e4,f32,e32}!=={fd,ed,f4d,e4d,f32d,e32d})errors=errors+1;if((^rr!==1'bx)&&rr!==rd)errors=errors+1;if((^r4!==1'bx)&&r4!==d4)errors=errors+1;if((^r32!==1'bx)&&r32!==d32)errors=errors+1;end
initial begin rst_n=0;winc=0;rinc=0;wdata=0;repeat(2)@(negedge clk);rst_n=1;repeat(40)begin@(negedge clk);winc=1;rinc=0;wdata=$urandom;end repeat(40)begin@(negedge clk);winc=0;rinc=1;end for(i=0;i<2500;i=i+1)begin@(negedge clk);winc=$urandom;rinc=$urandom;wdata=$urandom;end $finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
