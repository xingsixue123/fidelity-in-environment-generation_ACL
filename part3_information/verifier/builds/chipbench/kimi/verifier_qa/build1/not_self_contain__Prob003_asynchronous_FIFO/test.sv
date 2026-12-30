`timescale 1ns/1ps
module tb;reg wclk=0,rclk=0,wrstn,rrstn,winc,rinc;reg[7:0]wdata;wire fr,er,fd,ed;wire[7:0]rr,rd;integer errors=0,samples=0,mode=0,i;always #5 wclk=~wclk;always #7 rclk=~rclk;RefModule x(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,fr,er,rr);TopModule y(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,fd,ed,rd);
always@(negedge wclk)case(mode)1:begin winc=1;wdata=$urandom;end 2:winc=0;3:begin winc=$urandom;wdata=$urandom;end default:winc=0;endcase
always@(negedge rclk)case(mode)1:rinc=0;2:rinc=1;3:rinc=$urandom;default:rinc=0;endcase
always@(wclk or rclk or wrstn or rrstn)begin#0.2;samples=samples+1;if({fr,er}!=={fd,ed})errors=errors+1;if((^rr!==1'bx)&&rr!==rd)errors=errors+1;end
initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#23;wrstn=1;rrstn=1;#10;mode=1;#400;mode=2;#500;mode=3;#5000;$finish;end final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
