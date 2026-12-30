`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;reg[1:0]wave_choice=0;wire[4:0]wave,rwave;integer errors=0,samples=0,i,j;
 RefModule refm(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(rwave));TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave));
 always @(negedge clk)begin samples=samples+1;if(wave!==rwave)errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  for(j=0;j<4;j=j+1)begin@(posedge clk);wave_choice<=j;repeat(70)@(posedge clk);end
  for(i=0;i<500;i=i+1)begin@(posedge clk);if(i%17==0)wave_choice<=$urandom_range(0,3);if(i==333)rst_n<=0;if(i==335)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
