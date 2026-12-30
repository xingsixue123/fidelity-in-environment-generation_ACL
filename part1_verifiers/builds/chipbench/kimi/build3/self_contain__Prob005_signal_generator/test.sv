`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n;logic[1:0]wave_choice;wire[4:0]wave,rwave;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,wave_choice,wave);TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(rwave));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if(wave!==rwave)errors=errors+1;end
  initial begin rst_n=0;wave_choice=0;@(negedge clk);rst_n=1;
    repeat(45)@(negedge clk);wave_choice=1;repeat(50)@(negedge clk);wave_choice=2;repeat(50)@(negedge clk);
    for(k=0;k<600;k=k+1)begin wave_choice=$urandom_range(0,2);if(k%137==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
