`timescale 1ns/1ps
module tb;
 wire readM,rreadM;wire [15:0] address,raddress;wire [15:0] data,rdata;reg inputReady,reset_n,clk=0;
 wire [15:0] num_inst,rnum_inst,output_port,routput_port;reg [15:0] mem[0:255],rmem[0:255];
 reg [15:0] instruction;integer errors=0,samples=0,i,cycles;always #5 clk=~clk;
 assign data=(readM&&inputReady)?mem[address[7:0]]:16'bz;
 assign rdata=(rreadM&&inputReady)?rmem[raddress[7:0]]:16'bz;
 RefModule refd(rreadM,raddress,rdata,inputReady,reset_n,clk,rnum_inst,routput_port);
 TopModule dut(readM,address,data,inputReady,reset_n,clk,num_inst,output_port);
 function [15:0] rom_word(input [15:0] a);begin case(a)
  0:rom_word=16'h6112;1:rom_word=16'h4105;2:rom_word=16'h4203;3:rom_word=16'hfc40;4:rom_word=16'hf489;
  5:rom_word=16'hf48a;6:rom_word=16'hf48b;7:rom_word=16'hf48c;8:rom_word=16'hf48d;9:rom_word=16'hf48e;
  10:rom_word=16'hf48f;11:rom_word=16'h8502;12:rom_word=16'h4005;13:rom_word=16'h1282;14:rom_word=16'h4363;
  15:rom_word=16'h0281;16:rom_word=16'h2401;17:rom_word=16'h3401;18:rom_word=16'ha014;19:rom_word=16'h9015;
  20:rom_word=16'hfc19;21:rom_word=16'hf49c;22:rom_word=16'h9018;23:rom_word=16'h4000;24:rom_word=16'hfc1d;
  default:rom_word=16'h4000;endcase end endfunction
 always @(posedge clk)begin
  if(!readM&&data!==16'bz)mem[address[7:0]]<=data;
  if(!rreadM&&rdata!==16'bz)rmem[raddress[7:0]]<=rdata;
 end
 task check;begin #1;samples=samples+1;if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,rdata})begin if(errors==0)$display("first mismatch time=%0t dut=%b/%h/%h/%h/%h ref=%b/%h/%h/%h/%h",$time,readM,address,num_inst,output_port,data,rreadM,raddress,rnum_inst,routput_port,rdata);errors=errors+1;end end endtask
 initial begin
  for(i=0;i<256;i=i+1)begin instruction=rom_word(i);mem[i]=instruction;rmem[i]=instruction;end
  inputReady=1;reset_n=0;#2;check;repeat(2)begin @(posedge clk);check;end @(negedge clk)reset_n=1;
  for(cycles=0;cycles<100;cycles=cycles+1)begin @(negedge clk)inputReady=($urandom%5!=0);@(posedge clk);check;end
  reset_n=0;#0.1;check;$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
